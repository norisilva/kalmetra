import pytest

from kalmetra.care.domain.preferences import CarePreferences, InvalidPreferences


def test_out_of_the_box_every_alert_plays():
    assert CarePreferences() == CarePreferences(enabled=True, sound=True, volume=70, muted=frozenset())


@pytest.mark.parametrize("volume", [-1, 101])
def test_a_volume_out_of_range_is_refused(volume):
    with pytest.raises(InvalidPreferences) as refused:
        CarePreferences(volume=volume)
    assert refused.value.code == "invalid-volume"


def test_alerts_are_heard_only_with_care_and_its_sound_on():
    assert CarePreferences().heard
    assert not CarePreferences(enabled=False).heard
    assert not CarePreferences(sound=False).heard
