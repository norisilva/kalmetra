import json
from importlib.resources import files

import pytest

from kalmetra.care.application.alert_rules import ALERT_SPECS
from kalmetra.care.application.profiles import FACTORY, PROFILES

RULES = {"track_limit_warning", "lap_invalidated"}
CALM = RULES | {"yellow_flag", "blue_flag", "pit_limiter_on", "overtake_aid", "penalty_pending"}


@pytest.mark.parametrize(("name", "sound", "muted", "repeat", "large_text"), [
    ("standard", True, RULES, 1.5, False),
    ("more_sound", True, set(), 1.5, False),
    ("on_screen", False, set(), 1.5, True),
    ("essentials", True, CALM, 0, False),
])
def test_what_each_profile_turns_on(name, sound, muted, repeat, large_text):
    profile = PROFILES[name]

    assert (profile.sound, profile.muted, profile.car_alongside_repeat, profile.large_text) == (
        sound, muted, repeat, large_text)


def test_no_profile_takes_away_the_break_reminder_or_turns_the_alerts_off():
    for profile in PROFILES.values():
        assert profile.enabled and "break_reminder" not in profile.muted
        assert profile.muted <= ALERT_SPECS.keys()


def test_out_of_the_box_it_is_the_standard_profile():
    assert FACTORY == PROFILES["standard"]


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_every_profile_has_a_name_and_says_what_it_does(language):
    messages = json.loads(files("kalmetra.care.locales").joinpath(f"{language}.json").read_text("utf-8"))
    for name in PROFILES:
        assert messages[f"care.profile.{name}"] and messages[f"care.profile.{name}.about"]
