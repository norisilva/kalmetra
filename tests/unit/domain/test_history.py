import pytest

from kalmetra.domain.history import CarSummary


def car(**overrides) -> CarSummary:
    values = dict(car_index=3, is_player=False, is_ai=False, driver_name=None, team="476")
    return CarSummary(**(values | overrides))


def test_the_player_and_ai_drivers_keep_their_names():
    assert car(is_player=True, driver_name="Owner").driver_name == "Owner"
    assert car(is_ai=True, driver_name="LECLERC").driver_name == "LECLERC"


def test_another_person_is_never_named():
    with pytest.raises(ValueError):
        car(driver_name="SomeoneOnline")
