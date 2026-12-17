"""The signals from the recorder to whoever asks the API, through a real local port."""
import json

import pytest

from kalmetra.care.adapters.live.live_board import live_board
from kalmetra.care.adapters.live.live_feed import State, live_port
from kalmetra.care.adapters.live.live_signals import SignalStates, live_signals
from kalmetra.care.adapters.live.signal_sender import SignalSender
from kalmetra.care.domain.alerts import Alongside, Flag, OvertakeAid, SafetyCar, Signal, Topic
from tests.care.adapters.live.test_live_board import Clock

NOTHING_KNOWN = dict.fromkeys(SignalStates.model_fields)


class Channel:
    def __init__(self) -> None:
        self.clock = Clock()
        self.port = live_port(0)
        self.port.settimeout(0.2)
        self.sender = SignalSender(self.port.getsockname()[1], self.clock)
        self.live = live_signals(self.clock)
        self.board = live_board(self.clock)

    def receive(self) -> int:
        count = 0
        while True:
            try:
                data = self.port.recv(65536)
            except TimeoutError:
                return count
            self.live.received(data)
            self.board.received(data)
            count += 1

    def now(self) -> dict:
        return self.live.now().model_dump(mode="json", by_alias=True)


@pytest.fixture
def channel():
    channel = Channel()
    yield channel
    channel.sender.close()
    channel.port.close()


def heard(topic: Topic, value: object) -> list[Signal]:
    return [Signal(topic, value, 100.0)]


def test_every_signal_arrives_in_words(channel):
    channel.sender.hear([
        Signal(Topic.FLAG, Flag.BLUE, 100.0), Signal(Topic.SAFETY_CAR, SafetyCar.VIRTUAL, 100.0),
        Signal(Topic.IN_PIT_LANE, True, 100.0), Signal(Topic.PIT_LIMITER, False, 100.0),
        Signal(Topic.PIT_SPEED_MARGIN_KMH, -3, 100.0), Signal(Topic.PENDING_PENALTIES, 1, 100.0),
        Signal(Topic.TRACK_LIMIT_WARNINGS, 2, 100.0), Signal(Topic.LAP_INVALID, False, 100.0),
        Signal(Topic.OVERTAKE_AID, OvertakeAid.WING, 100.0), Signal(Topic.CAR_ALONGSIDE, Alongside.LEFT, 100.0),
        Signal(Topic.DRIVING, True, 100.0), Signal(Topic.START_LIGHTS, 3, 100.0)])
    channel.receive()

    now = channel.now()
    assert (now["schema"], now["state"]) == ("kalmetra.care.signals.v1", "playing")
    assert now["signals"] == {
        "flag": "blue", "safety_car": "virtual", "in_pit_lane": True, "pit_limiter": False, "pit_speed_margin_kmh": -3,
        "pending_penalties": 1, "track_limit_warnings": 2, "lap_invalid": False, "overtake_aid": "wing",
        "car_alongside": "left", "driving": True}
    [light] = now["moments"]
    assert (light["moment"], light["at"], light["params"]) == ("start_light", 100.0, {"count": 3})


def test_the_contract_has_a_field_for_every_state_the_game_tells():
    no_state = {Topic.START_LIGHTS, Topic.LIGHTS_OUT, Topic.RED_FLAG, Topic.SESSION_RESET, Topic.BREAK_REMINDER}

    assert set(SignalStates.model_fields) == {topic.value for topic in Topic if topic not in no_state}


def test_what_does_not_change_is_not_sent_again(channel):
    for _ in range(50):
        channel.sender.hear(heard(Topic.FLAG, Flag.GREEN))

    assert channel.receive() == 1


def test_the_speed_in_the_pit_lane_goes_at_the_pace_of_the_ticks(channel):
    channel.sender.tick(playing=True, enabled=True)
    channel.receive()
    for margin in range(20):  # it changes with every packet
        channel.sender.hear(heard(Topic.PIT_SPEED_MARGIN_KMH, margin))
    assert channel.receive() == 0
    channel.sender.tick(playing=True, enabled=True)

    assert channel.receive() == 1
    assert channel.now()["signals"]["pit_speed_margin_kmh"] == 19


def test_a_message_that_is_lost_is_made_up_for_within_a_second(channel):
    channel.sender.hear(heard(Topic.FLAG, Flag.BLUE))
    channel.port.recv(65536)  # nobody read it
    channel.clock.now += 1.0
    channel.sender.tick(playing=True, enabled=True)
    channel.receive()

    assert channel.now()["signals"]["flag"] == "blue"


@pytest.mark.parametrize(("playing", "enabled", "state"), [(False, True, "waiting"), (True, False, "off")])
def test_what_is_no_longer_known_is_said_to_be_unknown(channel, playing, enabled, state):
    channel.sender.hear(heard(Topic.FLAG, Flag.GREEN) + heard(Topic.RED_FLAG, None))
    channel.sender.tick(playing, enabled)
    channel.receive()

    assert (channel.now()["state"], channel.now()["signals"], channel.now()["moments"]) == (state, NOTHING_KNOWN, [])


def test_nothing_is_told_while_the_alerts_are_off(channel):
    channel.sender.tick(playing=True, enabled=False)
    channel.receive()
    channel.sender.hear(heard(Topic.FLAG, Flag.BLUE))

    assert channel.receive() == 0


def test_a_recorder_that_closes_says_so_at_once(channel):
    channel.sender.hear(heard(Topic.FLAG, Flag.BLUE))
    channel.sender.close()
    channel.receive()

    assert (channel.now()["state"], channel.now()["signals"]) == ("absent", NOTHING_KNOWN)


def test_signals_are_not_taken_for_an_empty_board_of_alerts(channel):
    channel.sender.hear(heard(Topic.FLAG, Flag.BLUE))
    channel.receive()

    assert channel.board.now().state is State.ABSENT


@pytest.mark.parametrize("wrong", [
    {"signals": {"flag": "purple"}}, {"signals": {"in_pit_lane": "yes"}}, {"signals": {"pending_penalties": -1}},
    {"moments": [{"id": 1, "moment": "made_up", "at": 1.0, "params": {}}]}, {"format": 2},
])
def test_what_the_recorder_could_not_have_sent_is_ignored(channel, wrong):
    channel.live.received(json.dumps({"format": 1, "state": "playing", "signals": {}, "moments": [], **wrong}).encode())

    assert channel.now()["state"] == "absent"
