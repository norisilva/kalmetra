import pytest

from kalmetra.domain.history import CarSummary, SessionKey


def car(**overrides) -> CarSummary:
    values = dict(car_index=3, is_player=False, is_ai=False, driver_name=None, team="476")
    return CarSummary(**(values | overrides))


def test_the_player_and_ai_drivers_keep_their_names():
    assert car(is_player=True, driver_name="Owner").driver_name == "Owner"
    assert car(is_ai=True, driver_name="LECLERC").driver_name == "LECLERC"


def test_another_person_is_never_named():
    with pytest.raises(ValueError):
        car(driver_name="SomeoneOnline")


def test_a_session_key_reads_back_from_its_text():
    key = SessionKey("f1_25", "bc669339a25c924e", 1_765_645_509_250)

    assert str(key) == "f1_25.bc669339a25c924e.1765645509250"
    assert SessionKey.parse(str(key)) == key


@pytest.mark.parametrize("text", ["", "f1_25", "f1_25.bc66", ".bc66.1", "f1_25..1", "f1_25.bc66.x1", "f1_25.bc66.²",
                                  "f1_25.bc66.0179", "f1_25.bc66.253402300800000", "f1_25.bc66.99999999999999999"])
def test_text_that_is_not_a_session_key_reads_as_nothing(text):
    assert SessionKey.parse(text) is None


def test_a_session_label_may_hold_dots():
    assert SessionKey.parse("game.a.b.7") == SessionKey("game", "a.b", 7)
