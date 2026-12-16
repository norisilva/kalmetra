import pytest

from kalmetra.care.adapters.sound.sound_alert_sink import SoundAlertSink
from kalmetra.care.adapters.sound.sound_table import SOUND_OF_ALERT, SOUNDS
from kalmetra.care.adapters.sound.tones import render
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
