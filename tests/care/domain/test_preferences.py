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


@pytest.mark.parametrize(("change", "code"), [
    ({"car_alongside_repeat": 0.5}, "invalid-repeat"), ({"car_alongside_repeat": 5.1}, "invalid-repeat"),
    ({"car_alongside_repeat": -1.0}, "invalid-repeat"), ({"car_alongside_repeat": float("nan")}, "invalid-repeat"),
    ({"break_every": 29}, "invalid-break-interval"), ({"break_every": 181}, "invalid-break-interval"),
])
def test_times_out_of_range_are_refused(change, code):
    with pytest.raises(InvalidPreferences) as refused:
        CarePreferences(**change)
    assert refused.value.code == code


def test_a_car_alongside_can_be_told_only_once():
    assert CarePreferences(car_alongside_repeat=0).car_alongside_repeat == 0
