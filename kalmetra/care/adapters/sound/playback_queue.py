import itertools
import threading
from dataclasses import dataclass

from kalmetra.care.domain.alerts import Alert


@dataclass(frozen=True)
class SoundRequest:
    samples: bytes
    alert: Alert


class PlaybackQueue:
    """Sounds waiting their turn, the most urgent first and equals in order of arrival."""

    def __init__(self, capacity: int = 8) -> None:
        self._capacity = capacity
        self._waiting: list[tuple[int, int, SoundRequest]] = []
        self._arrivals = itertools.count()
        self._lock = threading.Lock()

    def offer(self, request: SoundRequest) -> SoundRequest | None:
        """Returns the request a full queue had to lose, which may be this one."""
        with self._lock:
            self._waiting.append((request.alert.priority, next(self._arrivals), request))
            self._waiting.sort()
            return self._waiting.pop()[2] if len(self._waiting) > self._capacity else None

    def drop_expired(self, now: float) -> list[SoundRequest]:
        with self._lock:
            expired = [request for _, _, request in self._waiting if request.alert.expires_at < now]
            if expired:
                self._waiting = [item for item in self._waiting if item[2].alert.expires_at >= now]
            return expired

    def pop(self) -> SoundRequest | None:
        with self._lock:
            return self._waiting.pop(0)[2] if self._waiting else None
