import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from kalmetra.adapters.outbound.sqlite.session_store import SCHEMA_VERSION, NewerSchema, SqliteSessionStore
from kalmetra.domain.history import CarSummary, IndexedSession, LapSummary, SessionSummary
from kalmetra.domain.recording import SessionCategory, SessionDetails

STARTED = datetime(2026, 12, 13, 17, 5, 9, 250000, tzinfo=timezone.utc).timestamp()


def race(label: str = "bc669339a25c924e", laps: int = 2, part: int = 1) -> IndexedSession:
    return IndexedSession(
        game_id="f1_25",
        session_label=label,
        started_at=STARTED,
        ended_at=STARTED + 1338,
        packet_count=555_266,
        details=SessionDetails(SessionCategory.RACE, "race", "jeddah", online=False, extras=(("car", "f1-26"),)),
        summary=SessionSummary(
            finished=True,
            cars=(
                CarSummary(0, True, False, "Owner", "476", 2, 5, 13, 91234, 1342500, 5000, "finished"),
                CarSummary(1, False, False, None, "477", 1, 1, 13, 90111, 1339000, 0, "finished"),
            ),
            laps=tuple(LapSummary(0, n, 91000 + n, (30000, 31000, 30000 + n), True, 310) for n in range(1, laps + 1)),
            extras=(("game_mode", "grand-prix-23"), ("packet_format", "2026")),
        ),
        part=part,
    )


@pytest.fixture
def store(tmp_path):
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as opened:
        yield opened


def read(tmp_path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(f"file:{tmp_path / 'kalmetra.db'}?mode=ro", uri=True)) as reader:
        return reader.execute(sql).fetchall()


def test_a_session_is_stored_for_any_program_to_read(store, tmp_path):
    store.replace(str(tmp_path / "2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e.f1pcap"), "v1", [race()])

    assert read(tmp_path, "SELECT path FROM recordings") == [
        ("2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e.f1pcap",)
    ]
    assert read(tmp_path, "SELECT game, session_label, started_at, ended_at, packet_count, finished, category, "
                          "session_type, track, online FROM sessions") == [
        ("f1_25", "bc669339a25c924e", "2026-12-13T17:05:09.250Z", "2026-12-13T17:27:27.250Z", 555266, 1, "race",
         "race", "jeddah", 0)
    ]
    assert read(tmp_path, "SELECT name, value FROM session_extras ORDER BY name") == [
        ("car", "f1-26"), ("game_mode", "grand-prix-23"), ("packet_format", "2026")
    ]
    assert read(tmp_path, "SELECT car_index, is_player, driver_name, final_position, best_lap_ms, result FROM cars") == [
        (0, 1, "Owner", 2, 91234, "finished"), (1, 0, None, 1, 90111, "finished")
    ]
    assert read(tmp_path, "SELECT lap_number, lap_time_ms, sector1_ms, sector2_ms, sector3_ms, valid, top_speed_kmh "
                          "FROM laps ORDER BY lap_number") == [
        (1, 91001, 30000, 31000, 30001, 1, 310), (2, 91002, 30000, 31000, 30002, 1, 310)
    ]


def test_indexing_a_recording_again_replaces_what_was_there(store, tmp_path):
    location = str(tmp_path / "race.f1pcap")
    store.replace(location, "v1", [race(laps=5)])

    store.replace(location, "v2", [race(laps=2)])

    assert read(tmp_path, "SELECT count(*) FROM sessions") == [(1,)]
    assert read(tmp_path, "SELECT count(*) FROM laps") == [(2,)]
    assert store.is_indexed(location, "v2") and not store.is_indexed(location, "v1")


def test_an_unknown_recording_is_not_indexed(store, tmp_path):
    assert not store.is_indexed(str(tmp_path / "race.f1pcap"), "v1")


def test_a_recording_without_sessions_is_still_remembered(store, tmp_path):
    store.replace(str(tmp_path / "menus.f1pcap"), "v1", [])

    assert store.is_indexed(str(tmp_path / "menus.f1pcap"), "v1")


def test_an_unclassified_session_keeps_empty_classification(store, tmp_path):
    session = race()
    unclassified = IndexedSession(session.game_id, session.session_label, session.started_at, session.ended_at,
                                  session.packet_count, None, SessionSummary())

    store.replace(str(tmp_path / "race.f1pcap"), "v1", [unclassified])

    assert read(tmp_path, "SELECT finished, category, session_type, track, online FROM sessions") == [
        (0, None, None, None, None)
    ]


def test_the_schema_version_is_recorded(store, tmp_path):
    assert read(tmp_path, "PRAGMA user_version") == [(SCHEMA_VERSION,)]


def test_a_version_1_history_drops_the_values_that_meant_nothing(tmp_path):
    old = race()
    cars = (replace(old.summary.cars[0], best_lap_ms=0, total_time_ms=47654, result="retired"), old.summary.cars[1])
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as store:
        store.replace(str(tmp_path / "race.f1pcap"), "v1", [replace(old, summary=replace(old.summary, cars=cars))])
    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as database:
        database.execute("PRAGMA user_version = 1")

    SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path).close()

    assert read(tmp_path, "SELECT car_index, best_lap_ms, total_time_ms FROM cars ORDER BY car_index") == [
        (0, None, None), (1, 90111, 1339000)
    ]
    assert read(tmp_path, "PRAGMA user_version") == [(2,)]


def test_a_database_from_a_newer_kalmetra_is_left_alone(tmp_path):
    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as newer:
        newer.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")

    with pytest.raises(NewerSchema):
        SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path)


def test_each_session_keeps_the_part_of_its_recording(store, tmp_path):
    store.replace(str(tmp_path / "race_part2.f1pcap"), "v1", [race(part=2)])

    assert read(tmp_path, "SELECT session_label, part FROM sessions") == [("bc669339a25c924e", 2)]


def test_a_failure_while_replacing_keeps_what_the_history_had(store, tmp_path):
    location = str(tmp_path / "race.f1pcap")
    store.replace(location, "v1", [race(laps=3)])

    with pytest.raises(sqlite3.IntegrityError):
        store.replace(location, "v2", [race(laps=1), race(laps=1)])  # the same session twice

    assert read(tmp_path, "SELECT count(*) FROM laps") == [(3,)]
    assert store.is_indexed(location, "v1")


def test_more_than_three_sector_times_are_refused(store, tmp_path):
    session = race()
    four_sectors = replace(session, summary=replace(session.summary, laps=(LapSummary(0, 1, 90000, (1, 2, 3, 4), True),)))

    with pytest.raises(ValueError):
        store.replace(str(tmp_path / "race.f1pcap"), "v1", [four_sectors])


def test_a_store_opened_while_another_creates_the_history_waits_and_uses_it(tmp_path):
    database = tmp_path / "kalmetra.db"
    opened: list[object] = []
    with closing(sqlite3.connect(database, isolation_level=None)) as other:
        other.execute("PRAGMA journal_mode = WAL")
        other.execute("BEGIN IMMEDIATE")
        opening = threading.Thread(target=lambda: opened.append(_open_or_error(database, tmp_path)))
        opening.start()
        time.sleep(0.3)  # let the second store reach the lock
        other.execute("CREATE TABLE recordings (id INTEGER PRIMARY KEY, path TEXT, stamp TEXT, indexed_at TEXT)")
        other.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        other.execute("COMMIT")
        opening.join()

    assert opened == ["opened"]


def _open_or_error(database, directory) -> object:
    try:
        SqliteSessionStore(database, directory).close()
    except Exception as error:
        return error
    return "opened"
