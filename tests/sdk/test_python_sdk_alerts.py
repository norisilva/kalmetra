"""The alerts through the Python kit, from a real API and from answers it must survive."""
import dataclasses
import json
import socket
import threading

import pytest

import kalmetra_sdk
from kalmetra.care.domain.alerts import Topic
from kalmetra_sdk import AlertBoard, KalmetraApiError, KalmetraClient, KalmetraUnavailable
from tests.care.adapters.live.test_alert_stream import LiveApi, blue_flag
from tests.sdk.test_care_description import saved_description

EVENTS = b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n"
PLAYING = {"schema": "kalmetra.care.alerts.v1", "state": "playing", "alerts": []}


@pytest.fixture
def api():
    api = LiveApi()
    yield api
    api.close()


class Answers:
    """A server that gives each connection the next answer and hangs up; the last one repeats."""

    def __init__(self, *answers: bytes) -> None:
        self._answers = list(answers)
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{self._listener.getsockname()[1]}"
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        while True:
            try:
                connection, _ = self._listener.accept()
            except OSError:
                return
            with connection:
                connection.recv(65536)
                connection.sendall(self._answers.pop(0) if len(self._answers) > 1 else self._answers[0])

    def __enter__(self) -> "Answers":
        return self

    def __exit__(self, *_: object) -> None:
        self._listener.close()


def event(board: dict) -> bytes:
    return b"data: " + json.dumps(board).encode() + b"\n\n"


def follow(url: str):
    return KalmetraClient(url, timeout=2).follow_alerts(retry_after=0.01)


@pytest.mark.parametrize(("kit", "schema"), [("AlertBoard", "Board"), ("Alert", "LiveAlert")])
def test_the_kit_has_every_field_of_the_contract(kit, schema):
    described = saved_description()["components"]["schemas"][schema]

    assert {field.name for field in dataclasses.fields(getattr(kalmetra_sdk, kit))} == set(described["properties"])
    assert set(described["required"]) == set(described["properties"])


def test_the_alerts_that_hold_now(api):
    api.sender.tick(playing=True, enabled=True)
    api.sender.announce(blue_flag())
    boards = KalmetraClient(f"http://127.0.0.1:{api.port}").follow_alerts()
    while not (board := next(boards)).alerts:
        pass
    boards.close()

    assert KalmetraClient(f"http://127.0.0.1:{api.port}").alerts() == board
    [alert] = board.alerts
    assert (board.schema, board.state) == ("kalmetra.care.alerts.v1", "playing")
    assert (alert.alert, alert.text_key, alert.priority, alert.side) == (
        "blue_flag", "care.alert.blue_flag", 2, "both")


def test_each_change_comes_as_it_happens(api):
    boards = KalmetraClient(f"http://127.0.0.1:{api.port}").follow_alerts()
    assert next(boards).state == "absent"
    api.sender.tick(playing=True, enabled=True)
    api.sender.announce(blue_flag())
    while not (board := next(boards)).alerts:
        pass
    api.sender.end(Topic.FLAG)
    assert next(boards) == AlertBoard("kalmetra.care.alerts.v1", "playing", ())
    boards.close()


def test_a_lost_connection_is_told_once_and_then_made_again():
    unavailable = b'{"error": {"code": "api-unavailable"}}'
    down = b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: %d\r\n\r\n%s" % (len(unavailable), unavailable)
    with Answers(EVENTS + event(PLAYING), down, down, EVENTS + event(PLAYING)) as server:
        boards = follow(server.url)
        states = [next(boards).state for _ in range(3)]
        boards.close()

    assert states == ["playing", "lost", "playing"]


@pytest.mark.parametrize("other", [b"null", b'{"hello": 1}', b"hello"])
def test_what_is_no_board_counts_as_a_lost_connection(other):
    with Answers(EVENTS + b"data: " + other + b"\n\n", EVENTS + event(PLAYING)) as server:
        boards = follow(server.url)
        states = [next(boards).state for _ in range(2)]
        boards.close()

    assert states == ["lost", "playing"]


def test_not_even_a_sign_of_life_counts_as_a_lost_connection(monkeypatch):
    monkeypatch.setattr("kalmetra_sdk.alerts.SILENCE", 0.2)
    with socket.create_server(("127.0.0.1", 0)) as silent:  # it takes the connection and never answers
        boards = follow(f"http://127.0.0.1:{silent.getsockname()[1]}")
        assert next(boards).state == "lost"
        boards.close()


def test_an_event_cut_short_is_not_taken():
    with Answers(EVENTS + b'data: {"schema"', EVENTS + event(PLAYING)) as server:
        boards = follow(server.url)
        states = [next(boards).state for _ in range(2)]
        boards.close()

    assert states == ["lost", "playing"]


def test_fields_and_alerts_of_a_newer_kalmetra_do_not_stop_the_program():
    newer = {**PLAYING, "weather": "rain", "alerts": [
        {"id": 1, "alert": "car_alongside", "priority": 1, "side": "left", "at": 1.5, "params": {}, "gap": 0.4,
         "text_key": "care.alert.car_alongside"}]}
    with Answers(EVENTS + b": still here\n\n" + event(newer)) as server:
        boards = follow(server.url)
        [alert] = next(boards).alerts
        boards.close()

    assert (alert.alert, alert.side) == ("car_alongside", "left")


def test_a_kalmetra_without_alerts_is_an_error_and_not_a_wait_without_end():
    missing = b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n"
    with Answers(missing) as server, pytest.raises(KalmetraApiError) as failure:
        next(follow(server.url))

    assert failure.value.status == 404


def test_asking_once_with_no_api_says_it_is_unavailable():
    with socket.create_server(("127.0.0.1", 0)) as taken:
        port = taken.getsockname()[1]
    with pytest.raises(KalmetraUnavailable):
        KalmetraClient(f"http://127.0.0.1:{port}", timeout=2).alerts()
