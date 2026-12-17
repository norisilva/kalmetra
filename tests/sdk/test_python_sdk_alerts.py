"""The alerts through the Python kit, from a real API and from answers it must survive."""
import json
import socket
import threading
import types
import typing

import pytest

import kalmetra_sdk
from kalmetra.care.adapters.live.signal_sender import SignalSender
from kalmetra.care.domain.alerts import Flag, Signal, Topic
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


@pytest.mark.parametrize(("kit", "schema"), [
    ("AlertBoard", "Board"), ("Alert", "LiveAlert"), ("Signals", "Signals"), ("SignalStates", "SignalStates"),
    ("Moment", "Moment"), ("AlertStats", "AlertStats"), ("SoundCounts", "SoundCounts")])
def test_the_kit_has_every_field_of_the_contract(kit, schema):
    described = saved_description()["components"]["schemas"][schema]

    hints = typing.get_type_hints(getattr(kalmetra_sdk, kit))
    assert {name: kinds_of(a_type) for name, a_type in hints.items()} == {
        name: described_kinds(field) for name, field in described["properties"].items()}
    assert set(described["required"]) == set(described["properties"])


def kinds_of(a_type: object) -> set[str]:
    if isinstance(a_type, types.UnionType):
        return set().union(*map(kinds_of, typing.get_args(a_type)))
    plain = typing.get_origin(a_type) or a_type
    return {{str: "string", int: "integer", float: "number", bool: "boolean", tuple: "array",
             types.NoneType: "null"}.get(plain, "object")}


def described_kinds(field: dict) -> set[str]:
    if "anyOf" in field:
        return set().union(*map(described_kinds, field["anyOf"]))
    if "$ref" in field:
        return described_kinds(saved_description()["components"]["schemas"][field["$ref"].rsplit("/", 1)[1]])
    return {field["type"]}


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
    monkeypatch.setattr("kalmetra_sdk.live.SILENCE", 0.2)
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


def test_the_signals_come_as_they_change_and_a_lost_connection_leaves_nothing_known(api):
    client = KalmetraClient(f"http://127.0.0.1:{api.port}")
    told = client.follow_signals(retry_after=0.01)
    assert (next(told).state, client.signals().state) == ("absent", "absent")
    sender = SignalSender(api.boards.getsockname()[1])
    sender.hear([Signal(Topic.FLAG, Flag.BLUE, 5.0), Signal(Topic.START_LIGHTS, 2, 6.0)])
    now = next(told)
    told.close()
    sender.close()

    assert (now.schema, now.state, now.signals.flag, now.signals.safety_car) == (
        "kalmetra.care.signals.v1", "playing", "blue", None)
    assert [(moment.moment, moment.at, moment.params) for moment in now.moments] == [("start_light", 6.0, {"count": 2})]

    with Answers(EVENTS) as server:
        lost = next(KalmetraClient(server.url, timeout=2).follow_signals())
    assert (lost.state, lost.signals.flag, lost.moments) == ("lost", None, ())


def test_what_became_of_the_sounds():
    counts = {"played": 3, "expired": 1, "queue_full": 0, "muted": 0, "no_output": 2}
    body = json.dumps({"state": "playing", "sound": counts}).encode()
    with Answers(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body)) as server:
        stats = KalmetraClient(server.url, timeout=2).alert_stats()

    assert (stats.state, stats.sound.played, stats.sound.no_output) == ("playing", 3, 2)


def test_without_a_recording_there_is_nothing_about_the_sounds(api):
    assert KalmetraClient(f"http://127.0.0.1:{api.port}").alert_stats() == kalmetra_sdk.AlertStats("absent", None)
