"""One rule for each thing the game tells. A new alert is a new rule here and a line in `RULES`."""
from collections.abc import Mapping
from typing import Protocol

from kalmetra.care.application.alert_switches import AlertSwitches
from kalmetra.care.domain.alerts import Alongside, Flag, OvertakeAid, SafetyCar, Side, Topic

LIMITER_GRACE = 1.0
LIMITER_REPEAT = 2.0
SPEEDING_REPEAT = 1.0
SPEEDING_REARMS_BELOW = -2.0

NOT_READ = object()  # the value before the first reading of a topic


class AlertDesk(Protocol):
    """What a rule works with."""

    values: Mapping[Topic, object]  # the last known of each topic
    switches: AlertSwitches  # as the driver wants them now

    def announce(self, key: str, topic: Topic, at: float, side: Side = Side.BOTH, **params: object) -> None:
        """Nothing when the driver switched it off."""

    def hold(self, key: str | None, topic: Topic, at: float) -> None:
        """Announces the alert of a state that lasts. Without one, or with it switched off, ends the last."""

    def end(self, topic: Topic) -> None: ...


class Rule:
    """Made anew when the session starts over, so what it remembers is always of now."""

    topics: tuple[Topic, ...]
    reads_unknown = False  # whether a value of None tells it something; to the others what was known still holds

    def __init__(self, desk: AlertDesk) -> None:
        self._desk = desk

    def read(self, topic: Topic, previous: object, value: object, at: float) -> None:
        raise NotImplementedError

    def tick(self, now: float) -> None:
        """About every 50 ms, for what repeats."""


class MomentRule(Rule):
    """What happens once, and is told every time."""

    topics = (Topic.START_LIGHTS, Topic.LIGHTS_OUT, Topic.RED_FLAG)
    reads_unknown = True

    def read(self, topic: Topic, previous: object, value: object, at: float) -> None:
        if topic is Topic.START_LIGHTS:
            self._desk.announce("start_light", topic, at, count=value)
        else:
            self._desk.announce("lights_out" if topic is Topic.LIGHTS_OUT else "red_flag", topic, at)


class ChangeRule(Rule):
    """Alerts only on a change: the first reading marks where it starts."""

    def read(self, topic: Topic, previous: object, value: object, at: float) -> None:
        if previous is not NOT_READ and value != previous:
            self._changed(topic, previous, value, at)

    def _changed(self, topic: Topic, previous: object, value: object, at: float) -> None:
        raise NotImplementedError

    def _safety_car_out(self) -> bool:
        return self._desk.values.get(Topic.SAFETY_CAR) in (SafetyCar.FULL, SafetyCar.VIRTUAL)


class FlagRule(ChangeRule):
    topics = (Topic.FLAG,)

    def _changed(self, topic: Topic, previous: object, value: object, at: float) -> None:
        key = {Flag.BLUE: "blue_flag", Flag.YELLOW: "yellow_flag"}.get(value)
        self._desk.hold(None if value == Flag.YELLOW and self._safety_car_out() else key, topic, at)


class SafetyCarRule(ChangeRule):
    topics = (Topic.SAFETY_CAR,)

    def _changed(self, topic: Topic, previous: object, value: object, at: float) -> None:
        key = {SafetyCar.FULL: "safety_car", SafetyCar.VIRTUAL: "virtual_safety_car"}.get(value)
        self._desk.hold(key, topic, at)


class OvertakeAidRule(ChangeRule):
    topics = (Topic.OVERTAKE_AID,)

    def _changed(self, topic: Topic, previous: object, value: object, at: float) -> None:
        under_caution = self._safety_car_out() or self._desk.values.get(Topic.FLAG) == Flag.YELLOW
        self._desk.hold(None if value == OvertakeAid.NONE or under_caution else "overtake_aid", topic, at)


class LapInvalidRule(ChangeRule):
    topics = (Topic.LAP_INVALID,)

    def _changed(self, topic: Topic, previous: object, value: object, at: float) -> None:
        self._desk.hold("lap_invalidated" if value else None, topic, at)


class CountRule(ChangeRule):
    """What only matters when there is one more."""

    topics = (Topic.PENDING_PENALTIES, Topic.TRACK_LIMIT_WARNINGS)

    def _changed(self, topic: Topic, previous: object, value: object, at: float) -> None:
        if value <= previous:
            return
        if topic is Topic.PENDING_PENALTIES:
            self._desk.announce("penalty_pending", topic, at)
        else:
            self._desk.announce("track_limit_warning", topic, at, count=value)


class PitLimiterRule(Rule):
    """The limiter left on after the pit lane."""

    topics = (Topic.IN_PIT_LANE, Topic.PIT_LIMITER)

    def __init__(self, desk: AlertDesk) -> None:
        super().__init__(desk)
        self._next_alert_at: float | None = None

    def read(self, topic: Topic, previous: object, value: object, at: float) -> None:
        left_the_pits = topic is Topic.IN_PIT_LANE and previous is True and not value
        if left_the_pits and self._desk.values.get(Topic.PIT_LIMITER):
            self._next_alert_at = at + LIMITER_GRACE
        elif bool(value) is (topic is Topic.IN_PIT_LANE):  # back in the pits, or turned off
            self._next_alert_at = None
            self._desk.end(Topic.PIT_LIMITER)

    def tick(self, now: float) -> None:
        if self._next_alert_at is not None and now >= self._next_alert_at:
            self._next_alert_at = now + LIMITER_REPEAT
            self._desk.announce("pit_limiter_on", Topic.PIT_LIMITER, now)


class PitSpeedRule(Rule):
    topics = (Topic.PIT_SPEED_MARGIN_KMH,)
    reads_unknown = True  # None is out of the pit lane

    def __init__(self, desk: AlertDesk) -> None:
        super().__init__(desk)
        self._last_alert: float | None = None

    def read(self, topic: Topic, previous: object, value: object, at: float) -> None:
        if value is None or value < SPEEDING_REARMS_BELOW:
            self._last_alert = None
            self._desk.end(topic)
        elif value > 0 and self._last_alert is None and previous is not NOT_READ and (previous is None or previous <= 0):
            self._alert(at)

    def tick(self, now: float) -> None:
        margin = self._desk.values.get(Topic.PIT_SPEED_MARGIN_KMH)
        if self._last_alert is not None and margin > 0 and now - self._last_alert >= SPEEDING_REPEAT:
            self._alert(now)

    def _alert(self, at: float) -> None:
        self._last_alert = at
        self._desk.announce("pit_speeding", Topic.PIT_SPEED_MARGIN_KMH, at)


class CarAlongsideRule(Rule):
    """The only state that alerts on the first reading too: after a pause the car is still there to be hit."""

    topics = (Topic.CAR_ALONGSIDE,)

    def __init__(self, desk: AlertDesk) -> None:
        super().__init__(desk)
        self._side: Side | None = None
        self._last_alert = 0.0

    def read(self, topic: Topic, previous: object, value: object, at: float) -> None:
        if value == previous:
            return
        self._side = {Alongside.LEFT: Side.LEFT, Alongside.RIGHT: Side.RIGHT, Alongside.BOTH: Side.BOTH}.get(value)
        if self._side is None:
            self._desk.end(topic)
        else:
            self._alert(at)

    def tick(self, now: float) -> None:
        every = self._desk.switches.car_alongside_repeat
        if self._side is not None and every and now - self._last_alert >= every:
            self._alert(now)

    def _alert(self, at: float) -> None:
        self._last_alert = at
        self._desk.announce("car_alongside", Topic.CAR_ALONGSIDE, at, side=self._side)


class DrivingRule(Rule):
    """Who is back on the track has nothing of a break on the screen."""

    topics = (Topic.DRIVING,)

    def read(self, topic: Topic, previous: object, value: object, at: float) -> None:
        if value:
            self._desk.end(Topic.BREAK_REMINDER)


RULES: tuple[type[Rule], ...] = (MomentRule, FlagRule, SafetyCarRule, OvertakeAidRule, LapInvalidRule, CountRule,
                                 PitLimiterRule, PitSpeedRule, CarAlongsideRule, DrivingRule)
