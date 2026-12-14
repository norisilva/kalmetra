import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from kalmetra.adapters.outbound.sqlite.history_reader import SqliteHistoryReader
from kalmetra.adapters.outbound.sqlite.session_store import SqliteSessionStore
from kalmetra.domain.history import (
    CarSummary,
    IndexedSession,
    LapSummary,
    PlayerResult,
    SessionFilter,
    SessionKey,
    SessionSummary,
)
from kalmetra.domain.recording import SessionCategory, SessionDetails

BASE = datetime(2026, 12, 13, 17, 0, tzinfo=timezone.utc).timestamp()


def session(label: str, minutes: int, track: str = "jeddah", online: bool = False, finished: bool = True,
            category: SessionCategory = SessionCategory.RACE) -> IndexedSession:
    started = BASE + minutes * 60 + 0.25
    return IndexedSession(
        game_id="f1_25", session_label=label, started_at=started, ended_at=started + 600, packet_count=1000,
        details=SessionDetails(category, category.value, track, online, extras=(("car", "f1-26"),)),
        summary=SessionSummary(
            finished=finished,
            cars=(CarSummary(1, False, True, "LECLERC", "477"), CarSummary(0, True, False, "Owner", "476", 1)),
            laps=(LapSummary(1, 1, 92000, (30000, 31000, 31000), True, 301),
                  LapSummary(0, 2, 91000, (30000, 30500, 30500), False),
                  LapSummary(0, 1, 91500, (30000, 31000, 30500), True, 310)),
            extras=(("total_laps", "5"),),
        ),
    )


def key_of(label: str, minutes: int) -> SessionKey:
    return SessionKey("f1_25", label, round((BASE + minutes * 60 + 0.25) * 1000))


@pytest.fixture
def history(tmp_path) -> SqliteHistoryReader:
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as store:
        store.replace(str(tmp_path / "a.f1pcap"), "v1", [session("aa", 0), session("bb", 30, track="miami", online=True)])
        store.replace(str(tmp_path / "c.f1pcap"), "v1", [session("cc", 60, finished=False,
                                                                 category=SessionCategory.QUALIFYING)])
    return SqliteHistoryReader(tmp_path / "kalmetra.db")


def labels(page) -> list[str]:
    return [stored.key.session_label for stored in page.sessions]


def test_sessions_come_newest_first_with_the_total(history):
    page = history.sessions(SessionFilter(), limit=2, offset=0)

    assert labels(page) == ["cc", "bb"] and page.total == 3
    assert labels(history.sessions(SessionFilter(), limit=2, offset=2)) == ["aa"]


def test_a_stored_session_has_everything_the_history_knows(history):
    stored = history.session(key_of("aa", 0))

    assert stored.key == key_of("aa", 0)
    assert (stored.part, stored.ended_at_ms - stored.key.started_at_ms, stored.packet_count, stored.finished) == (
        1, 600_000, 1000, True)
    assert (stored.category, stored.session_type, stored.track, stored.online) == ("race", "race", "jeddah", False)
    assert dict(stored.extras) == {"car": "f1-26", "total_laps": "5"}


@pytest.mark.parametrize("session_filter, expected", [
    (SessionFilter(track="miami"), ["bb"]),
    (SessionFilter(online=False), ["cc", "aa"]),
    (SessionFilter(finished=False), ["cc"]),
    (SessionFilter(category="qualifying"), ["cc"]),
    (SessionFilter(session_type="race", game_id="f1_25"), ["bb", "aa"]),
    (SessionFilter(game_id="other"), []),
    (SessionFilter(since_ms=key_of("bb", 30).started_at_ms), ["cc", "bb"]),
    (SessionFilter(until_ms=key_of("bb", 30).started_at_ms), ["bb", "aa"]),
])
def test_sessions_can_be_filtered(history, session_filter, expected):
    page = history.sessions(session_filter, limit=50, offset=0)

    assert labels(page) == expected and page.total == len(expected)


def test_cars_come_in_car_order(history):
    cars = history.cars(key_of("aa", 0))

    assert [(car.car_index, car.driver_name, car.final_position) for car in cars] == [(0, "Owner", 1),
                                                                                       (1, "LECLERC", None)]


def test_laps_come_by_car_and_lap_and_can_be_narrowed_to_one_car(history):
    laps = history.laps(key_of("aa", 0), car_index=None)

    assert [(lap.car_index, lap.lap_number) for lap in laps] == [(0, 1), (0, 2), (1, 1)]
    assert laps[0] == LapSummary(0, 1, 91500, (30000, 31000, 30500), True, 310)
    assert [(lap.car_index, lap.lap_number) for lap in history.laps(key_of("aa", 0), car_index=1)] == [(1, 1)]


def test_an_unknown_session_reads_as_nothing(history):
    missing = SessionKey("f1_25", "aa", 1)

    assert (history.session(missing), history.cars(missing), history.laps(missing, None)) == (None, None, None)


def test_without_a_history_there_are_no_sessions(tmp_path):
    reader = SqliteHistoryReader(tmp_path / "kalmetra.db")

    assert reader.sessions(SessionFilter(), limit=50, offset=0).total == 0
    assert reader.session(key_of("aa", 0)) is None
    assert not (tmp_path / "kalmetra.db").exists()


def test_reading_never_writes_to_the_history(history, tmp_path):
    database = Path(tmp_path / "kalmetra.db")
    before = database.stat().st_mtime_ns

    history.sessions(SessionFilter(), limit=50, offset=0)
    history.laps(key_of("aa", 0), None)

    assert database.stat().st_mtime_ns == before


def test_a_renamed_recording_lists_its_sessions_once_and_the_one_read_last_answers(tmp_path):
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as store:
        store.replace(str(tmp_path / "a.f1pcap"), "v1", [session("aa", 0, track="old")])
        store.replace(str(tmp_path / "renamed.f1pcap"), "v1", [session("aa", 0, track="new")])
    reader = SqliteHistoryReader(tmp_path / "kalmetra.db")

    page = reader.sessions(SessionFilter(), limit=50, offset=0)

    assert (page.total, [stored.track for stored in page.sessions]) == (1, ["new"])
    assert reader.session(key_of("aa", 0)).track == "new"


def test_a_history_not_yet_created_reads_as_empty(tmp_path):
    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as empty:
        empty.execute("PRAGMA user_version = 0")

    assert SqliteHistoryReader(tmp_path / "kalmetra.db").sessions(SessionFilter(), 50, 0).total == 0


def test_times_up_to_the_last_year_filter_without_failing(history):
    latest = SessionKey("f1_25", "aa", 253_402_300_799_999)

    assert history.sessions(SessionFilter(since_ms=latest.started_at_ms), 50, 0).total == 0
    assert history.sessions(SessionFilter(until_ms=-62_135_596_800_000), 50, 0).total == 0
    assert history.session(latest) is None


def test_each_session_tells_how_the_player_did(history):
    stored = history.session(key_of("aa", 0))

    assert stored.player == PlayerResult(car_index=0, final_position=1, best_lap_ms=91500, laps_completed=2)


def test_the_best_lap_from_the_final_classification_wins_over_the_lap_history(tmp_path):
    session_with_result = session("dd", 0)
    owner = CarSummary(0, True, False, "Owner", "476", final_position=3, laps_completed=13, best_lap_ms=90000)
    summary = session_with_result.summary
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as store:
        store.replace(str(tmp_path / "d.f1pcap"), "v1",
                      [replace(session_with_result, summary=replace(summary, cars=(owner,)))])

    stored = SqliteHistoryReader(tmp_path / "kalmetra.db").sessions(SessionFilter(), 50, 0).sessions[0]

    assert stored.player == PlayerResult(0, final_position=3, best_lap_ms=90000, laps_completed=13)


def test_a_session_without_the_player_car_has_no_player_result(tmp_path):
    spectated = session("ee", 0)
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as store:
        store.replace(str(tmp_path / "e.f1pcap"), "v1", [replace(spectated, summary=replace(spectated.summary, cars=()))])

    assert SqliteHistoryReader(tmp_path / "kalmetra.db").sessions(SessionFilter(), 50, 0).sessions[0].player is None
