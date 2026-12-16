"""Ready-made choices of how to get the alerts. A new one is a new line in `PROFILES`.

Each says how someone wants to be told, never why.
"""
from kalmetra.care.application.alert_rules import ALERT_SPECS, Level
from kalmetra.care.domain.preferences import CarePreferences


def _beyond(level: Level) -> frozenset[str]:
    return frozenset(name for name, spec in ALERT_SPECS.items() if spec.level > level)


PROFILES = {
    "standard": CarePreferences(muted=_beyond(Level.ESSENTIAL)),
    "more_sound": CarePreferences(),
    "on_screen": CarePreferences(sound=False, large_text=True),
    "essentials": CarePreferences(muted=_beyond(Level.URGENT), car_alongside_repeat=0),
}
FACTORY = PROFILES["standard"]
