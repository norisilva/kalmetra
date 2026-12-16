import itertools
from dataclasses import dataclass

from kalmetra.care.domain.alerts import Alert, Topic


@dataclass(frozen=True)
class ShownAlert:
    id: int  # a new one each time, so an alert that repeats can be told from one that stays
    alert: Alert


class AlertBoard:
    """The alerts a screen has to show now, one for each topic."""

    def __init__(self, first_id: int = 1) -> None:
        self._ids = itertools.count(first_id)
        self._shown: dict[Topic, ShownAlert] = {}

    def announce(self, alert: Alert) -> None:
        self._shown[alert.topic] = ShownAlert(next(self._ids), alert)

    def end(self, topic: Topic) -> bool:
        """Whether it changed anything."""
        return self._shown.pop(topic, None) is not None

    def drop_over(self, now: float) -> bool:
        """Takes out the alerts of a moment whose time is over. Whether it changed anything."""
        over = [topic for topic, shown in self._shown.items() if _is_over(shown.alert, now)]
        for topic in over:
            del self._shown[topic]
        return bool(over)

    def shown(self) -> list[ShownAlert]:
        """The most urgent first, then the newest."""
        return sorted(self._shown.values(), key=lambda shown: (shown.alert.priority, -shown.id))


def _is_over(alert: Alert, now: float) -> bool:
    return alert.shown_for is not None and now >= alert.at + alert.shown_for
