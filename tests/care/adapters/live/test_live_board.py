"""From the recorder to whoever asks the API, through a real local port."""
import json
import socket
from collections.abc import Iterator

import pytest

from kalmetra.care.adapters.live.board_sender import BoardSender
from kalmetra.care.adapters.live.live_board import live_board, live_sound
from kalmetra.care.adapters.live.live_feed import State, live_port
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
        self.port = live_port(0)
        self.port.settimeout(0.2)
        self.sender = BoardSender(self.port.getsockname()[1], self.clock)
        self.live = live_board(self.clock)
        self.sounds = live_sound(self.clock)

    def receive(self) -> int:
        """How many boards came."""
        count = 0
        for data in self.messages():
            self.live.received(data)
            self.sounds.received(data)
            count += "alerts" in json.loads(data)
        return count

    def messages(self) -> Iterator[bytes]:
        while True:
            try:
                yield self.port.recv(65536)
            except TimeoutError:
                return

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
    list(channel.messages())  # nobody read them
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
    assert (channel.live.now().state, channel.names()) == (State.ABSENT, [])


def test_a_recorder_that_goes_quiet_takes_its_alerts_with_it(channel):
    channel.sender.announce(BLUE)
    channel.receive()
    channel.clock.now += 2.9
    assert channel.names() == ["blue_flag"]
    channel.clock.now += 0.2
    assert (channel.live.now().state, channel.names()) == (State.ABSENT, [])


def test_a_recorder_that_closes_says_so_at_once(channel):
    channel.sender.announce(BLUE)
    channel.sender.close()
    channel.receive()
    assert (channel.live.now().state, channel.names()) == (State.ABSENT, [])


@pytest.mark.parametrize("data", [
    b"", b"\xff\xfe", b"[]", b"{}", json.dumps({"format": 2, "state": "playing", "alerts": []}).encode(),
    json.dumps({"format": 1, "state": "playing", "alerts": [{"id": "x"}]}).encode(),
])
def test_what_no_recorder_of_this_version_would_send_is_ignored(channel, data):
    channel.sender.announce(BLUE)
    channel.receive()
    channel.live.received(data)
    assert channel.names() == ["blue_flag"]


def test_a_recorder_that_closed_is_not_told_again_when_it_goes_quiet(channel):
    channel.sender.close()
    channel.receive()
    told = channel.live.now()
    channel.clock.now += 10.0

    assert channel.live.now() == told


def test_sending_never_fails_the_alerts(channel):
    channel.port.close()
    for _ in range(5):
        channel.sender.announce(BLUE)
        channel.sender.end(Topic.FLAG)


def test_sending_after_it_closed_never_fails_either(channel):
    channel.sender.close()
    channel.sender.announce(BLUE)


def test_only_this_computer_can_reach_the_port():
    with live_port(0) as port:
        assert port.getsockname()[0] == "127.0.0.1"


def test_a_port_in_use_is_told():
    with live_port(0) as port, pytest.raises(OSError):
        live_port(port.getsockname()[1])


def test_the_port_is_for_udp():
    with live_port(0) as port:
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


COUNTS = {"played": 3, "expired": 1, "queue_full": 0, "muted": 0, "no_output": 0}


@pytest.fixture
def sounding(channel):
    channel.sender.close()
    channel.sender = BoardSender(channel.port.getsockname()[1], channel.clock, sound_counts=lambda: COUNTS)
    list(channel.messages())
    return channel


def test_what_became_of_the_sounds_is_told(sounding):
    sounding.sender.tick(playing=True, enabled=True)
    sounding.receive()

    assert sounding.sounds.now().model_dump(mode="json") == {"state": "playing", "sound": COUNTS}


def test_alerts_that_repeat_never_hold_back_what_became_of_the_sounds(sounding):
    for step in range(160):  # eight seconds over the pit lane speed limit
        sounding.clock.now = 100.0 + step * 0.05
        if step % 20 == 0:
            sounding.sender.announce(BLUE)
        sounding.sender.tick(playing=True, enabled=True)

    assert sum("sound" in json.loads(data) for data in sounding.messages()) == 8


def test_the_sounds_are_told_about_once_a_second(sounding):
    for step in range(60):  # three seconds
        sounding.clock.now = 100.0 + step * 0.05
        sounding.sender.tick(playing=True, enabled=True)

    assert sum("sound" in json.loads(data) for data in sounding.messages()) == 3


def test_a_recorder_that_closes_takes_its_sounds_with_it(sounding):
    sounding.sender.tick(playing=True, enabled=True)
    sounding.sender.close()
    sounding.receive()

    assert sounding.sounds.now().model_dump(mode="json") == {"state": "absent", "sound": None}


def test_without_sound_the_state_of_the_recording_is_still_told(channel):
    channel.sender.tick(playing=True, enabled=True)
    channel.receive()

    assert channel.sounds.now().model_dump(mode="json") == {"state": "playing", "sound": None}
