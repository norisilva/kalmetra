import threading
from collections import Counter, deque
from dataclasses import dataclass
from enum import Enum

from kalmetra.care.domain.alerts import Alert, Side


class Outcome(Enum):
    PLAYED = "played"
    EXPIRED = "expired"
    QUEUE_FULL = "queue_full"
    MUTED = "muted"
    NO_OUTPUT = "no_output"


@dataclass(frozen=True)
class PlaybackEvent:
    text_key: str
    side: Side
    alerted_at: float
    at: float
    outcome: Outcome

    @property
    def waited(self) -> float:
        return self.at - self.alerted_at


class PlaybackLog:
    """What became of each alert's sound: totals since the start, and the latest ones. In memory only."""

    def __init__(self, size: int = 256) -> None:
        self._totals: Counter[Outcome] = Counter()
        self._latest: deque[PlaybackEvent] = deque(maxlen=size)
        self._lock = threading.Lock()

    def add(self, alert: Alert, at: float, outcome: Outcome) -> None:
        event = PlaybackEvent(alert.text_key, alert.side, alert.at, at, outcome)
        with self._lock:
            self._totals[outcome] += 1
            self._latest.append(event)

    def counts(self) -> dict[Outcome, int]:
        with self._lock:
            return {outcome: self._totals[outcome] for outcome in Outcome}

    def latest(self) -> list[PlaybackEvent]:
        with self._lock:
            return list(self._latest)
