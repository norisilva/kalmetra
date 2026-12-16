from dataclasses import dataclass, field

from kalmetra.care.application.ports import AlertSink
from kalmetra.care.domain.alerts import Alert, Flag, OvertakeAid, SafetyCar, Signal, Topic

SILENCE_RESETS_AFTER = 0.5
LIMITER_GRACE = 1.0
LIMITER_REPEAT = 2.0
SPEEDING_REPEAT = 1.0
SPEEDING_REARMS_BELOW = -2.0
MOMENT = 5.0  # seconds on the screen for what happened and is over


@dataclass(frozen=True)
class AlertSpec:
    priority: int  # 1 is the most urgent
    deadline: float  # seconds an alert may wait before it is no use
    shown_for: float | None = None  # on a screen; None while the condition behind it holds


ALERT_SPECS = {
    "start_light": AlertSpec(1, 0.2, MOMENT),
    "lights_out": AlertSpec(1, 0.2, MOMENT),
    "red_flag": AlertSpec(2, 1.0, MOMENT),
    "safety_car": AlertSpec(2, 1.0),
    "virtual_safety_car": AlertSpec(2, 1.0),
    "yellow_flag": AlertSpec(2, 1.0),
    "blue_flag": AlertSpec(2, 1.0),
    "pit_speeding": AlertSpec(2, 0.3),
    "pit_limiter_on": AlertSpec(3, 1.0),
    "overtake_aid": AlertSpec(4, 1.0),
    "penalty_pending": AlertSpec(5, 3.0, MOMENT),
    "track_limit_warning": AlertSpec(5, 3.0, MOMENT),
    "lap_invalidated": AlertSpec(6, 3.0, MOMENT),
}


@dataclass(frozen=True)
class AlertSwitches:
    enabled: bool = True
    muted: frozenset[str] = frozenset()


@dataclass
class _PitLimiter:
    exited_at: float | None = None
    next_alert_at: float | None = None


@dataclass
class _State:
    values: dict[Topic, object] = field(default_factory=dict)
    limiter: _PitLimiter = field(default_factory=_PitLimiter)
    last_speeding_alert: float | None = None
    open_alerts: dict[Topic, str] = field(default_factory=dict)  # raised and not ended: the screen still shows them


class AlertRules:
    """Decides when what the game shows becomes an alert: only on a change, never on the first reading."""

    def __init__(self, sink: AlertSink, switches: AlertSwitches = AlertSwitches()) -> None:
        self._sink = sink
        self._switches = switches
        self._state = _State()
        self._last_heard: float | None = None
        self._silent = False

    @property
    def playing(self) -> bool:
        """Whether the game was heard from a moment ago."""
        return self._last_heard is not None and not self._silent

    def heard(self, at: float) -> None:
        self._last_heard = at
        self._silent = False

    def switch(self, switches: AlertSwitches) -> None:
        """From now on. An alert switched off while it holds ends here."""
        self._switches = switches
        for topic, key in list(self._state.open_alerts.items()):
            if not self._switched_on(key):
                self._end(topic)

    def feed(self, signals: list[Signal]) -> None:
        for signal in signals:
            self._apply(signal)

    def tick(self, now: float) -> None:
        if self._last_heard is not None and now - self._last_heard > SILENCE_RESETS_AFTER:
            if not self._silent:
                self._silent = True
                self._forget()
            return
        self._repeat_limiter(now)
        self._repeat_speeding(now)

    def _repeat_limiter(self, now: float) -> None:
        limiter = self._state.limiter
        if limiter.exited_at is None:
            return
        due = limiter.next_alert_at if limiter.next_alert_at is not None else limiter.exited_at + LIMITER_GRACE
        if now >= due:
            self._raise("pit_limiter_on", Topic.PIT_LIMITER, now)
            limiter.next_alert_at = now + LIMITER_REPEAT

    def _repeat_speeding(self, now: float) -> None:
        state = self._state
        margin = state.values.get(Topic.PIT_SPEED_MARGIN_KMH)
        last = state.last_speeding_alert
        if last is not None and margin is not None and margin > 0 and now - last >= SPEEDING_REPEAT:
            state.last_speeding_alert = now
            self._raise("pit_speeding", Topic.PIT_SPEED_MARGIN_KMH, now)

    def _forget(self) -> None:
        still_open, self._state = self._state.open_alerts, _State()  # first: a sink that fails must not keep the old
        for topic in still_open:
            self._sink.end(topic)

    def _end(self, topic: Topic) -> None:
        if self._state.open_alerts.pop(topic, None) is not None:
            self._sink.end(topic)

    def _apply(self, signal: Signal) -> None:
        topic, value, at = signal.topic, signal.value, signal.at
        if topic is Topic.SESSION_RESET:
            self._forget()
        elif topic is Topic.START_LIGHTS:
            self._raise("start_light", topic, at, count=value)
        elif topic is Topic.LIGHTS_OUT:
            self._raise("lights_out", topic, at)
        elif topic is Topic.RED_FLAG:
            self._raise("red_flag", topic, at)
        else:
            self._apply_state(topic, value, at)

    def _apply_state(self, topic: Topic, value: object, at: float) -> None:
        if value is None and topic is not Topic.PIT_SPEED_MARGIN_KMH:
            return  # not known for now: what was known still holds
        values = self._state.values
        first = topic not in values
        previous = values.get(topic)
        values[topic] = value
        if topic is Topic.PIT_LIMITER:
            self._on_limiter(value)
        elif topic is Topic.IN_PIT_LANE:
            self._on_pit_lane(first, previous, value, at)
        elif topic is Topic.PIT_SPEED_MARGIN_KMH:
            self._on_pit_speed(first, previous, value, at)
        elif not first and value != previous:
            self._on_change(topic, previous, value, at)

    def _on_change(self, topic: Topic, previous: object, value: object, at: float) -> None:
        if topic is Topic.FLAG:
            self._on_flag(value, at)
        elif topic is Topic.SAFETY_CAR:
            self._on_safety_car(value, at)
        elif topic is Topic.OVERTAKE_AID:
            self._ended_or(value == OvertakeAid.NONE, topic, "overtake_aid", at, quiet=self._under_caution())
        elif topic is Topic.LAP_INVALID:
            self._ended_or(not value, topic, "lap_invalidated", at)
        elif topic is Topic.PENDING_PENALTIES and value > previous:
            self._raise("penalty_pending", topic, at)
        elif topic is Topic.TRACK_LIMIT_WARNINGS and value > previous:
            self._raise("track_limit_warning", topic, at, count=value)

    def _on_flag(self, value: object, at: float) -> None:
        key = {Flag.BLUE: "blue_flag", Flag.YELLOW: "yellow_flag"}.get(value)
        quiet = value == Flag.YELLOW and self._safety_car_out()
        self._ended_or(key is None, Topic.FLAG, key, at, quiet=quiet)

    def _on_safety_car(self, value: object, at: float) -> None:
        key = {SafetyCar.FULL: "safety_car", SafetyCar.VIRTUAL: "virtual_safety_car"}.get(value)
        self._ended_or(key is None, Topic.SAFETY_CAR, key, at)

    def _ended_or(self, over: bool, topic: Topic, key: str | None, at: float, quiet: bool = False) -> None:
        if over or quiet or not self._switched_on(key):
            self._end(topic)
        else:
            self._raise(key, topic, at)

    def _safety_car_out(self) -> bool:
        return self._state.values.get(Topic.SAFETY_CAR) in (SafetyCar.FULL, SafetyCar.VIRTUAL)

    def _under_caution(self) -> bool:
        return self._safety_car_out() or self._state.values.get(Topic.FLAG) == Flag.YELLOW

    def _on_pit_lane(self, first: bool, previous: object, value: object, at: float) -> None:
        limiter = self._state.limiter
        if value:
            self._end(Topic.PIT_LIMITER)
            limiter.exited_at = None
            limiter.next_alert_at = None
        elif not first and previous and self._state.values.get(Topic.PIT_LIMITER):
            limiter.exited_at = at

    def _on_limiter(self, value: object) -> None:
        limiter = self._state.limiter
        if not value:
            self._end(Topic.PIT_LIMITER)
            limiter.exited_at = None
            limiter.next_alert_at = None

    def _on_pit_speed(self, first: bool, previous: object, margin: object, at: float) -> None:
        state = self._state
        if margin is None or margin < SPEEDING_REARMS_BELOW:
            state.last_speeding_alert = None
            self._end(Topic.PIT_SPEED_MARGIN_KMH)
        elif margin > 0 and not first and (previous is None or previous <= 0) and state.last_speeding_alert is None:
            state.last_speeding_alert = at
            self._raise("pit_speeding", Topic.PIT_SPEED_MARGIN_KMH, at)

    def _switched_on(self, key: str) -> bool:
        return self._switches.enabled and key not in self._switches.muted

    def _raise(self, key: str, topic: Topic, at: float, **params: object) -> None:
        if not self._switched_on(key):
            return
        spec = ALERT_SPECS[key]
        self._state.open_alerts[topic] = key
        self._sink.announce(Alert(topic, f"care.alert.{key}", spec.priority, at, at + spec.deadline, params=params,
                                  shown_for=spec.shown_for))
