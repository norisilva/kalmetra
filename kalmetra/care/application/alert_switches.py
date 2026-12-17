from dataclasses import dataclass

from kalmetra.care.domain.preferences import CarePreferences


@dataclass(frozen=True)
class AlertSwitches:
    enabled: bool = True
    muted: frozenset[str] = frozenset()
    car_alongside_repeat: float = 1.5  # seconds; 0 for never

    @classmethod
    def wanted(cls, preferences: CarePreferences) -> "AlertSwitches":
        return cls(preferences.enabled, preferences.muted, preferences.car_alongside_repeat)

    def allow(self, key: str) -> bool:
        return self.enabled and key not in self.muted
