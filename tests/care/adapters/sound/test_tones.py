from array import array

import pytest

from kalmetra.care.adapters.sound.tones import PEAK, SAMPLE_RATE, Beep, render
from kalmetra.care.domain.alerts import Side

BEEP = (Beep((1000.0,), 0.1),)
CHORD = (Beep((1175.0, 1760.0), 0.12, fades=True),)


def channels(samples: bytes) -> tuple[array, array]:
    both = array("h", samples)
    return both[::2], both[1::2]


def test_a_beep_lasts_what_it_says_in_two_channels_of_16_bits():
    assert len(render(BEEP, Side.BOTH, 70)) == int(0.1 * SAMPLE_RATE) * 2 * 2


def test_the_pause_after_a_beep_is_silent():
    left, _ = channels(render((Beep((440.0,), 0.1, pause_after=0.05),), Side.BOTH, 70))
    assert len(left) == round(0.15 * SAMPLE_RATE)
    assert not any(left[round(0.1 * SAMPLE_RATE):])


def test_the_left_side_leaves_the_right_ear_in_true_silence():
    left, right = channels(render(BEEP, Side.LEFT, 70))
    assert any(left) and not any(right)


def test_the_right_side_leaves_the_left_ear_in_true_silence():
    left, right = channels(render(BEEP, Side.RIGHT, 70))
    assert any(right) and not any(left)


def test_both_sides_hear_the_same():
    left, right = channels(render(BEEP, Side.BOTH, 70))
    assert left == right and any(left)


@pytest.mark.parametrize("beeps", [BEEP, CHORD])
def test_a_beep_starts_and_ends_at_zero_so_it_does_not_click(beeps):
    left, _ = channels(render(beeps, Side.BOTH, 100))
    assert left[0] == 0 and left[-1] == 0
    assert max(map(abs, left[:10])) < 0.05 * PEAK


@pytest.mark.parametrize("beeps", [BEEP, CHORD])
@pytest.mark.parametrize("volume", [0, 1, 70, 100])
def test_no_sample_passes_the_volume_chosen(beeps, volume):
    left, _ = channels(render(beeps, Side.BOTH, volume))
    assert max(map(abs, left)) <= PEAK * volume / 100


def test_a_volume_over_the_ceiling_plays_at_the_ceiling():
    assert render(BEEP, Side.BOTH, 500) == render(BEEP, Side.BOTH, 100)


def test_a_fading_beep_gets_quieter():
    left, _ = channels(render(CHORD, Side.BOTH, 100))
    third = len(left) // 3
    assert max(map(abs, left[-third:])) < 0.5 * max(map(abs, left[:third]))
