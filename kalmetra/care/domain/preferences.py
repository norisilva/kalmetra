from dataclasses import dataclass

DEFAULT_VOLUME = 70


class InvalidPreferences(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class CarePreferences:
    enabled: bool = True
    sound: bool = True
    volume: int = DEFAULT_VOLUME
    muted: frozenset[str] = frozenset()  # names of alerts that do not play

    def __post_init__(self) -> None:
        if not 0 <= self.volume <= 100:
            raise InvalidPreferences("invalid-volume")

    @property
    def heard(self) -> bool:
        return self.enabled and self.sound
