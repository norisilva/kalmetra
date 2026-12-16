from dataclasses import dataclass
from enum import IntEnum

from kalmetra.care.application.alert_switches import AlertSwitches
from kalmetra.care.application.ports import AlertSink
from kalmetra.care.application.topic_rules import NOT_READ, RULES, Rule
from kalmetra.care.domain.alerts import Alert, Side, Signal, Topic

SILENCE_RESETS_AFTER = 0.5
MOMENT = 5.0  # seconds on the screen for what happened and is over


class Level(IntEnum):
    """The quietest choice in which an alert still comes."""

    URGENT = 1
    ESSENTIAL = 2
    ALL = 3


@dataclass(frozen=True)
class AlertSpec:
    priority: int  # 1 is the most urgent
    deadline: float  # seconds an alert may wait before it is no use
    level: Level
    shown_for: float | None = None  # on a screen; None while the condition behind it holds


ALERT_SPECS = {
    "start_light": AlertSpec(1, 0.2, Level.URGENT, MOMENT),
    "lights_out": AlertSpec(1, 0.2, Level.URGENT, MOMENT),
    "car_alongside": AlertSpec(1, 0.5, Level.URGENT),
    "red_flag": AlertSpec(2, 1.0, Level.URGENT, MOMENT),
    "safety_car": AlertSpec(2, 1.0, Level.URGENT),
    "virtual_safety_car": AlertSpec(2, 1.0, Level.URGENT),
    "yellow_flag": AlertSpec(2, 1.0, Level.ESSENTIAL),
    "blue_flag": AlertSpec(2, 1.0, Level.ESSENTIAL),
    "pit_speeding": AlertSpec(2, 0.3, Level.URGENT),
    "pit_limiter_on": AlertSpec(3, 1.0, Level.ESSENTIAL),
    "overtake_aid": AlertSpec(4, 1.0, Level.ESSENTIAL),
    "penalty_pending": AlertSpec(5, 3.0, Level.ESSENTIAL, MOMENT),
    "track_limit_warning": AlertSpec(5, 3.0, Level.ALL, MOMENT),
    "lap_invalidated": AlertSpec(6, 3.0, Level.ALL, MOMENT),
    "break_reminder": AlertSpec(7, 5.0, Level.URGENT, 60.0),  # never while driving, so it is in nobody's way
}


_OUTLIVES_THE_GAME = frozenset({Topic.BREAK_REMINDER})  # it comes just as the game goes quiet


class AlertRules:
    """Takes each signal to the rule of its topic, and what the rules decide to the sink."""

    def __init__(self, sink: AlertSink, switches: AlertSwitches = AlertSwitches()) -> None:
        self._sink = sink
        self.switches = switches
        self._last_heard: float | None = None
        self._silent = False
        self._start_over()

    def _start_over(self) -> None:
        self.values: dict[Topic, object] = {}
        self._open_alerts: dict[Topic, str] = {}  # raised and not ended: the screen still shows them
        self._rules = [rule(self) for rule in RULES]
        self._rule_of: dict[Topic, Rule] = {topic: rule for rule in self._rules for topic in rule.topics}

    @property
    def playing(self) -> bool:
        """Whether the game was heard from a moment ago."""
        return self._last_heard is not None and not self._silent

    def heard(self, at: float) -> None:
        self._last_heard = at
        self._silent = False

    def switch(self, switches: AlertSwitches) -> None:
        """From now on. An alert switched off while it holds ends here."""
        self.switches = switches
        for topic, key in list(self._open_alerts.items()):
            if not switches.allow(key):
                self.end(topic)

    def feed(self, signals: list[Signal]) -> None:
        for signal in signals:
            if signal.topic is Topic.SESSION_RESET:
                self._forget()
            else:
                self._read(signal)

    def tick(self, now: float) -> None:
        if self._last_heard is not None and now - self._last_heard > SILENCE_RESETS_AFTER:
            if not self._silent:
                self._silent = True
                self._forget()
            return
        for rule in self._rules:
            rule.tick(now)

    def announce(self, key: str, topic: Topic, at: float, side: Side = Side.BOTH, **params: object) -> None:
        if not self.switches.allow(key):
            return
        spec = ALERT_SPECS[key]
        self._open_alerts[topic] = key
        self._sink.announce(Alert(topic, f"care.alert.{key}", spec.priority, at, at + spec.deadline, side, params,
                                  spec.shown_for))

    def hold(self, key: str | None, topic: Topic, at: float) -> None:
        if key is None or not self.switches.allow(key):
            self.end(topic)
        else:
            self.announce(key, topic, at)

    def end(self, topic: Topic) -> None:
        if self._open_alerts.pop(topic, None) is not None:
            self._sink.end(topic)

    def _forget(self) -> None:
        still_open = self._open_alerts
        self._start_over()  # first: a sink that fails must not keep the old
        self._open_alerts = {topic: key for topic, key in still_open.items() if topic in _OUTLIVES_THE_GAME}
        for topic in still_open:
            if topic not in _OUTLIVES_THE_GAME:
                self._sink.end(topic)

    def _read(self, signal: Signal) -> None:
        rule = self._rule_of[signal.topic]
        if signal.value is None and not rule.reads_unknown:
            return
        previous = self.values.get(signal.topic, NOT_READ)
        self.values[signal.topic] = signal.value
        rule.read(signal.topic, previous, signal.value, signal.at)
