from array import array

import pytest

from kalmetra.care.adapters.sound.sound_alert_sink import SoundAlertSink
from kalmetra.care.adapters.sound.sound_table import SOUND_OF_ALERT, SOUNDS
from kalmetra.care.adapters.sound.tones import FRAME_BYTES, render
from kalmetra.care.domain.alerts import Side, Topic
from tests.care.adapters.sound.fakes import an_alert


class FakePlayer:
    def __init__(self) -> None:
        self.played = []

    def play(self, samples, alert) -> None:
        self.played.append((samples, alert))


@pytest.mark.parametrize("side", list(Side))
def test_an_alert_plays_its_sound_on_its_side_at_the_volume_chosen(side):
    player = FakePlayer()
    alert = an_alert("pit_speeding", side=side)
    SoundAlertSink(player, volume=40).announce(alert)
    expected = render(SOUNDS[SOUND_OF_ALERT["care.alert.pit_speeding"]], side, 40)
    assert player.played == [(expected, alert)]


def test_the_volume_can_change_while_it_runs():
    player = FakePlayer()
    sink = SoundAlertSink(player, volume=40)
    sink.set_volume(10)
    sink.announce(an_alert("blue_flag"))
    assert player.played[0][0] == render(SOUNDS["blue"], Side.BOTH, 10)


def test_the_end_of_a_condition_makes_no_sound():
    player = FakePlayer()
    SoundAlertSink(player, volume=70).end(Topic.FLAG)
    assert player.played == []


def ears(samples: bytes) -> tuple[array, array]:
    assert len(samples) % FRAME_BYTES == 0
    both = array("h", samples)
    return both[::2], both[1::2]


def played(side: Side) -> tuple[array, array]:
    player = FakePlayer()
    SoundAlertSink(player, volume=100).announce(an_alert("car_alongside", side=side))
    return ears(player.played[0][0])


def test_a_car_on_one_side_is_heard_only_in_that_ear():
    left, right = played(Side.LEFT)
    assert any(left) and not any(right)
    left, right = played(Side.RIGHT)
    assert any(right) and not any(left)


def test_cars_on_both_sides_are_heard_on_the_left_and_only_then_on_the_right():
    left, right = played(Side.BOTH)
    last_on_the_left = max(i for i, level in enumerate(left) if level)
    first_on_the_right = min(i for i, level in enumerate(right) if level)

    assert last_on_the_left < first_on_the_right
