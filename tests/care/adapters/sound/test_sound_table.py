from kalmetra.care.adapters.sound.sound_table import SOUND_OF_ALERT, SOUNDS
from kalmetra.care.application.alert_rules import ALERT_SPECS


def test_every_alert_has_a_sound():
    assert set(SOUND_OF_ALERT) == {f"care.alert.{name}" for name in ALERT_SPECS}
    assert set(SOUND_OF_ALERT.values()) == set(SOUNDS)


def test_there_are_few_enough_sounds_to_tell_apart():
    while_driving = [beeps for sound, beeps in SOUNDS.items() if sound != "break"]
    tones = {tuple(beep.frequencies for beep in beeps) for beeps in while_driving}
    assert len(tones) <= 7
