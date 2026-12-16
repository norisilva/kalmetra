"""From the recorder to whoever asks the API, through a real local port."""
import json
import socket

import pytest

from kalmetra.care.adapters.live.board_sender import BoardSender
from kalmetra.care.adapters.live.live_board import Board, LiveBoard, State, board_port
from kalmetra.care.domain.alerts import Alert, Side, Topic

BLUE = Alert(Topic.FLAG, "care.alert.blue_flag", 2, 100.0, 101.0)
LIGHT = Alert(Topic.START_LIGHTS, "care.alert.start_light", 1, 100.0, 100.2, Side.LEFT, {"count": 3}, shown_for=5.0)


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class Channel:
    def __init__(self) -> None:
        self.clock = Clock()
        self.port = board_port(0)
        self.port.settimeout(0.2)
        self.sender = BoardSender(self.port.getsockname()[1], self.clock)
        self.live = LiveBoard(self.clock)

    def receive(self) -> int:
        """How many messages came."""
        count = 0
        while True:
            try:
                self.live.received(self.port.recv(65536))
            except TimeoutError:
                return count
            count += 1

    def names(self) -> list[str]:
        return [alert.alert for alert in self.live.now().alerts]


@pytest.fixture
def channel():
    channel = Channel()
    yield channel
    channel.sender.close()
    channel.port.close()


def test_an_alert_arrives_whole_and_leaves_when_it_ends(channel):
    channel.sender.tick(playing=True, enabled=True)
    channel.sender.announce(LIGHT)
    channel.receive()
    board = channel.live.now()
    assert board.state is State.PLAYING
    [light] = board.alerts
    assert (light.alert, light.priority, light.side, light.at, light.params) == (
        "start_light", 1, "left", 100.0, {"count": 3})
    channel.sender.end(Topic.START_LIGHTS)
    channel.receive()
    assert channel.names() == []


def test_a_moment_leaves_by_itself(channel):
    channel.sender.announce(LIGHT)
    channel.clock.now = 105.0
    channel.sender.tick(playing=True, enabled=True)
    channel.receive()
    assert channel.names() == []


def test_a_message_that_is_lost_is_made_up_for_within_a_second(channel):
    channel.sender.tick(playing=True, enabled=True)
    channel.sender.announce(BLUE)
    channel.port.recv(65536), channel.port.recv(65536)  # nobody read them
    channel.clock.now = 101.0
    channel.sender.tick(playing=True, enabled=True)
    channel.receive()
    assert channel.names() == ["blue_flag"]


def test_with_nothing_new_it_only_says_once_a_second_that_it_is_there(channel):
    for step in range(60):  # three seconds
        channel.clock.now = 100.0 + step * 0.05
        channel.sender.tick(playing=True, enabled=True)
    assert channel.receive() == 3


@pytest.mark.parametrize(("playing", "enabled", "state"), [
    (True, True, State.PLAYING), (False, True, State.WAITING), (True, False, State.OFF), (False, False, State.OFF),
])
def test_silence_is_never_taken_for_all_clear(channel, playing, enabled, state):
    channel.sender.tick(playing, enabled)
    channel.receive()
    assert channel.live.now().state is state


def test_a_change_of_state_is_told_at_once(channel):
    channel.sender.tick(playing=True, enabled=True)
    channel.sender.tick(playing=False, enabled=True)
    channel.receive()
    assert channel.live.now().state is State.WAITING


def test_before_any_recorder_it_says_there_is_none(channel):
    assert channel.live.now() == Board(state=State.ABSENT)


def test_a_recorder_that_goes_quiet_takes_its_alerts_with_it(channel):
    channel.sender.announce(BLUE)
    channel.receive()
    channel.clock.now += 2.9
    assert channel.names() == ["blue_flag"]
    channel.clock.now += 0.2
    assert channel.live.now() == Board(state=State.ABSENT)


def test_a_recorder_that_closes_says_so_at_once(channel):
    channel.sender.announce(BLUE)
    channel.sender.close()
    channel.receive()
    assert channel.live.now() == Board(state=State.ABSENT)


@pytest.mark.parametrize("data", [
    b"", b"\xff\xfe", b"[]", b"{}", json.dumps({"format": 2, "state": "playing", "alerts": []}).encode(),
    json.dumps({"format": 1, "state": "playing", "alerts": [{"id": "x"}]}).encode(),
])
def test_what_no_recorder_of_this_version_would_send_is_ignored(channel, data):
    channel.sender.announce(BLUE)
    channel.receive()
    channel.live.received(data)
    assert channel.names() == ["blue_flag"]


def test_sending_never_fails_the_alerts(channel):
    channel.port.close()
    for _ in range(5):
        channel.sender.announce(BLUE)
        channel.sender.end(Topic.FLAG)


def test_sending_after_it_closed_never_fails_either(channel):
    channel.sender.close()
    channel.sender.announce(BLUE)


def test_only_this_computer_can_reach_the_port():
    with board_port(0) as port:
        assert port.getsockname()[0] == "127.0.0.1"


def test_a_port_in_use_is_told():
    with board_port(0) as port, pytest.raises(OSError):
        board_port(port.getsockname()[1])


def test_the_port_is_for_udp():
    with board_port(0) as port:
        assert port.type == socket.SOCK_DGRAM


def sent(board: dict) -> bytes:
    return json.dumps({"format": 1, "state": "playing", "alerts": [board]}).encode()


GOOD = {"id": 1, "alert": "red_flag", "priority": 2, "side": "both", "at": 100.0, "params": {}}


@pytest.mark.parametrize("wrong", [
    {"alert": "made_up"}, {"priority": -5}, {"alert": "blue_flag", "priority": 1}, {"at": 1e308},
    {"params": {"count": "<script>"}}, {"params": {"other": 1}}, {"id": -1},
])
def test_an_alert_that_the_recorder_could_not_have_sent_never_reaches_the_screen(channel, wrong):
    channel.live.received(sent({**GOOD, **wrong}))
    assert channel.names() == []


def test_not_a_number_is_refused_and_so_is_a_message_too_big(channel):
    channel.live.received(sent({**GOOD}).replace(b"100.0", b"NaN"))
    channel.live.received(sent({**GOOD, "params": {"count": 3}}) + b" " * 70_000)
    assert channel.names() == []


def test_what_the_recorder_sends_is_accepted(channel):
    channel.live.received(sent({**GOOD, "alert": "start_light", "priority": 1, "params": {"count": 3}}))
    assert channel.names() == ["start_light"]
