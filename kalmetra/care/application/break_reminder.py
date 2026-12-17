from kalmetra.care.domain.alerts import Signal, Topic

BREAK_TAKEN = 600.0  # seconds without the game that count as a break
SETTLED_AFTER = 10.0  # seconds without driving, or without the game, as in a menu or a pause


class BreakReminder:
    """Knows when it is time to suggest a break, and waits until the driver has not been driving for a while."""

    def __init__(self, every: int) -> None:
        self.every = every  # minutes
        self._heard: float | None = None
        self._playing_since = 0.0
        self._counting_since = 0.0
        self._drove: float | None = None

    def hear(self, signals: list[Signal]) -> None:
        at = signals[-1].at
        if self._heard is None or at - self._heard > BREAK_TAKEN:
            self._playing_since = self._counting_since = at
        self._heard = at
        for signal in signals:
            if signal.topic is Topic.DRIVING and signal.value:
                self._drove = signal.at

    def minutes_due(self, now: float) -> int | None:
        """How long the driver has been playing, once each time a break is due."""
        if self._heard is None or self._heard - self._counting_since < self.every * 60:
            return None
        if now - self._heard > BREAK_TAKEN or (self._drove is not None and now - self._drove <= SETTLED_AFTER):
            return None
        self._counting_since = self._heard
        return round((self._heard - self._playing_since) / 60)
