import itertools
from collections import deque
from dataclasses import dataclass

from kalmetra.care.domain.alerts import Signal, Topic

MOMENTS = frozenset({Topic.START_LIGHTS, Topic.LIGHTS_OUT, Topic.RED_FLAG})  # told once, when they happen
MOMENT_STAYS = 5.0
MOST_MOMENTS = 16


@dataclass(frozen=True)
class Moment:
    id: int
    topic: Topic
    value: object
    at: float


class SignalBoard:
    """What the game shows the driver now. A topic that is not here is not known."""

    def __init__(self, first_id: int = 1) -> None:
        self._ids = itertools.count(first_id)
        self._moments: deque[Moment] = deque(maxlen=MOST_MOMENTS)
        self.states: dict[Topic, object] = {}

    @property
    def moments(self) -> list[Moment]:
        return list(self._moments)

    def hear(self, signal: Signal) -> bool:
        """Whether it changed anything."""
        if signal.topic is Topic.SESSION_RESET:
            return self.forget()
        if signal.topic in MOMENTS:
            self._moments.append(Moment(next(self._ids), signal.topic, signal.value, signal.at))
            return True
        if signal.topic in self.states and self.states[signal.topic] == signal.value:
            return False
        self.states[signal.topic] = signal.value
        return True

    def drop_over(self, now: float) -> bool:
        """Takes out the moments whose time is over. Whether it changed anything."""
        changed = False
        while self._moments and now >= self._moments[0].at + MOMENT_STAYS:
            self._moments.popleft()
            changed = True
        return changed

    def forget(self) -> bool:
        """Whether it changed anything."""
        changed = bool(self.states or self._moments)
        self.states.clear()
        self._moments.clear()
        return changed
