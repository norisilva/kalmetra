import ast
import socket
import threading
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from kalmetra_sdk import (
    FolderPath,
    KalmetraApiError,
    KalmetraClient,
    KalmetraGame,
    KalmetraSettings,
    KalmetraUnavailable,
    Lap,
    Player,
    SessionList,
    Update,
)
from tests.history_data import key_of
from tests.sdk.live_api import RELEASE_PAGE, UPGRADE, live_api

KIT = Path(__file__).parents[2] / "sdk" / "python"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with live_api(tmp_path_factory.mktemp("history")) as url:
        yield KalmetraClient(url)


def test_it_tells_what_it_talks_to(client):
    info = client.info()

    assert (info.name, info.version, info.api_version) == ("kalmetra", "0.2.0", 1)


def test_sessions_come_newest_first_with_times_as_datetimes(client):
    page = client.sessions(limit=2)

    assert [s.session_label for s in page.sessions] == ["cc", "bb"]
    assert (page.total, page.limit, page.offset) == (3, 2, 0)
    assert page.sessions[1].started_at == datetime(2026, 12, 13, 17, 30, 0, 250000, tzinfo=timezone.utc)
    assert page.sessions[1].extras == {"car": "f1-26", "total_laps": "5"}


def test_sessions_are_filtered(client):
    assert [s.session_label for s in client.sessions(online=False, finished=True).sessions] == ["aa"]
    assert [s.session_label for s in client.sessions(track="miami").sessions] == ["bb"]
    assert [s.session_label for s in client.sessions(category="qualifying").sessions] == ["cc"]
    since = datetime(2026, 12, 13, 17, 20, tzinfo=timezone.utc)
    until = datetime(2026, 12, 13, 17, 40, tzinfo=timezone.utc)
    assert [s.session_label for s in client.sessions(since=since, until=until).sessions] == ["bb"]


def test_every_session_can_be_walked_a_page_at_a_time(client):
    assert [s.session_label for s in client.all_sessions(page_size=1)] == ["cc", "bb", "aa"]
    assert [s.session_label for s in client.all_sessions(game="f1_25", online=True)] == ["bb"]


def test_a_session_comes_with_its_cars_and_the_player_result(client):
    found = client.session(str(key_of("aa", 0)))

    assert found.id == "f1_25.aa." + str(key_of("aa", 0).started_at_ms)
    assert [(car.car_index, car.is_player, car.driver_name) for car in found.cars] == [(0, True, "Owner"),
                                                                                      (1, False, "LECLERC")]
    assert found.player == Player(car_index=0, final_position=1, best_lap_ms=91500, laps_completed=2)


def test_laps_of_a_session_or_of_one_car(client):
    laps = client.laps(str(key_of("aa", 0)), car=0)

    assert laps == [Lap(0, 1, 91500, (30000, 31000, 30500), True, 310), Lap(0, 2, 91000, (30000, 30500, 30500), False, None)]
    assert len(client.laps(str(key_of("aa", 0)))) == 3


def test_languages_and_their_messages(client):
    languages = client.languages()

    assert (languages.languages, languages.default) == (["en", "pt-BR"], "en")
    assert client.messages("en")["cli.description"].startswith("Kalmetra")


def test_a_new_version_is_checked_for_on_request(client):
    assert client.check_update() == Update(current_version="0.2.0", latest_version="0.3.0", newer=True,
                                           release_url=RELEASE_PAGE, notes="Faster.", upgrade_command=UPGRADE)


def test_an_api_error_keeps_its_status_and_code(client):
    with pytest.raises(KalmetraApiError) as missing:
        client.session("f1_25.missing.1")
    with pytest.raises(KalmetraApiError) as invalid:
        client.sessions(limit=0)

    assert (missing.value.status, missing.value.code) == (404, "session-not-found")
    assert missing.value.message
    assert (invalid.value.status, invalid.value.code) == (422, "invalid-request")


def test_a_time_without_a_zone_is_local_time(client):
    since = datetime(2026, 12, 13, 17, 20, tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
    until = datetime(2026, 12, 13, 17, 40, tzinfo=timezone.utc).astimezone().replace(tzinfo=None)

    assert [s.session_label for s in client.sessions(since=since, until=until).sessions] == ["bb"]


def test_a_time_without_a_zone_is_sent_with_the_zone_of_this_computer():
    empty_page = b'{"sessions": [], "total": 0, "limit": 50, "offset": 0}'
    answer = b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(empty_page), empty_page)
    naive = datetime(2026, 12, 13, 17, 20)

    with answering_once(answer) as (url, received):
        KalmetraClient(url, timeout=2).sessions(since=naive)

    sent = parse_qs(urlsplit(received[0].split()[1].decode()).query)["since"][0]
    assert datetime.fromisoformat(sent) == naive.astimezone()
    assert datetime.fromisoformat(sent).tzinfo is not None


def test_an_api_error_cut_short_still_keeps_its_status():
    answer = b"HTTP/1.1 500 Internal Server Error\r\nContent-Length: 100\r\nConnection: close\r\n\r\n{\"err"

    with answering_once(answer) as (url, _), pytest.raises(KalmetraApiError) as failure:
        KalmetraClient(url, timeout=2).info()

    assert (failure.value.status, failure.value.code) == (500, "http-error")


def test_a_dashboard_program_without_its_api_behind_it_is_an_api_not_running():
    body = b'{"error": {"code": "api-unavailable"}}'
    answer = b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(body), body)

    with answering_once(answer) as (url, _), pytest.raises(KalmetraUnavailable):
        KalmetraClient(url, timeout=2).info()


def test_a_session_that_moves_to_the_next_page_comes_once(client, monkeypatch):
    def labelled(*labels: str) -> list:
        return [replace(client.sessions(limit=1).sessions[0], id=label, session_label=label) for label in labels]

    pages = iter([SessionList(labelled("c", "b"), 3, 2, 0), SessionList(labelled("b", "a"), 4, 2, 2)])
    monkeypatch.setattr(client, "sessions", lambda **_: next(pages))

    assert [s.session_label for s in client.all_sessions(page_size=2)] == ["c", "b", "a"]


def test_a_proxy_of_the_environment_is_not_used(client, monkeypatch):
    port = unused_port()
    monkeypatch.setenv("HTTP_PROXY", f"http://127.0.0.1:{port}")
    monkeypatch.setenv("http_proxy", f"http://127.0.0.1:{port}")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)

    assert client.info().name == "kalmetra"


def test_an_api_that_is_not_running_is_told_apart():
    with pytest.raises(KalmetraUnavailable):
        KalmetraClient(f"http://127.0.0.1:{unused_port()}", timeout=2).info()


@pytest.mark.parametrize("answer", [b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nhello",
                                    b"SSH-2.0-OpenSSH_9.6\r\n"], ids=["not-json", "not-http"])
def test_another_program_at_the_address_is_told_apart(answer):
    with answering_once(answer) as (url, _), pytest.raises(KalmetraUnavailable):
        KalmetraClient(url, timeout=2).info()


def unused_port() -> int:
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        return unused.getsockname()[1]


@contextmanager
def answering_once(answer: bytes) -> Iterator[tuple[str, list[bytes]]]:
    listener = socket.create_server(("127.0.0.1", 0))
    received: list[bytes] = []

    def answer_one() -> None:
        connection, _ = listener.accept()
        with connection:
            received.append(connection.recv(65536))
            connection.sendall(answer)

    thread = threading.Thread(target=answer_one, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}", received
    finally:
        thread.join(5)
        listener.close()


def test_the_settings_are_read_and_changed_through_the_kit(client):
    together = KalmetraSettings(telemetry_port=20778, forward_port=20777, configure_game=True)

    assert client.settings() == KalmetraSettings(telemetry_port=20777, forward_port=None, configure_game=False)
    assert client.change_settings(together) == together
    assert client.settings() == together


def test_the_recordings_folder_is_told_and_opened_through_the_kit(client):
    where = client.recordings_folder()

    assert where == FolderPath(path=where.path) and where.path
    assert client.open_recordings_folder() == where


def test_the_recorded_game_is_read_through_the_kit(client):
    assert client.recorded_game() == KalmetraGame(id="f1_25", default_port=20777, can_configure=True)


def test_settings_that_cannot_work_come_back_as_an_api_error(client):
    with pytest.raises(KalmetraApiError) as refused:
        client.change_settings(KalmetraSettings(telemetry_port=20777, forward_port=20777, configure_game=False))

    assert (refused.value.status, refused.value.code) == (422, "settings-same-port")


def test_the_kit_is_written_for_the_oldest_python_it_promises():
    oldest = tomllib.loads((KIT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["requires-python"]
    version = tuple(map(int, oldest.removeprefix(">=").split(".")))

    for source in (KIT / "src").rglob("*.py"):
        ast.parse(source.read_text(encoding="utf-8"), feature_version=version)
