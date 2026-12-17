from dataclasses import dataclass

DEFAULT_VOLUME = 70
SHORTEST_REPEAT, LONGEST_REPEAT = 1.0, 5.0  # seconds
SHORTEST_BREAK_INTERVAL, LONGEST_BREAK_INTERVAL = 30, 180  # minutes


class InvalidPreferences(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class CarePreferences:
    enabled: bool = True
    sound: bool = True
    volume: int = DEFAULT_VOLUME
    muted: frozenset[str] = frozenset()  # names of alerts that do not come
    car_alongside_repeat: float = 1.5  # seconds between the beeps of a car that stays; 0 for only the first
    break_every: int = 60  # minutes of playing until a break is suggested
    large_text: bool = False  # on the page of the alerts
    read_out: bool = True  # by a screen reader, on that page

    def __post_init__(self) -> None:
        if not 0 <= self.volume <= 100:
            raise InvalidPreferences("invalid-volume")
        if self.car_alongside_repeat != 0 and not SHORTEST_REPEAT <= self.car_alongside_repeat <= LONGEST_REPEAT:
            raise InvalidPreferences("invalid-repeat")
        if not SHORTEST_BREAK_INTERVAL <= self.break_every <= LONGEST_BREAK_INTERVAL:
            raise InvalidPreferences("invalid-break-interval")

    @property
    def heard(self) -> bool:
        return self.enabled and self.sound
