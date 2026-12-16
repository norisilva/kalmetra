from dataclasses import dataclass, field
from enum import Enum, IntEnum


class Topic(Enum):
    FLAG = "flag"
    SAFETY_CAR = "safety_car"
    IN_PIT_LANE = "in_pit_lane"
    PIT_LIMITER = "pit_limiter"
    PIT_SPEED_MARGIN_KMH = "pit_speed_margin_kmh"
    PENDING_PENALTIES = "pending_penalties"
    TRACK_LIMIT_WARNINGS = "track_limit_warnings"
    LAP_INVALID = "lap_invalid"
    OVERTAKE_AID = "overtake_aid"
    CAR_ALONGSIDE = "car_alongside"
    DRIVING = "driving"
    RED_FLAG = "red_flag"
    START_LIGHTS = "start_lights"
    LIGHTS_OUT = "lights_out"
    SESSION_RESET = "session_reset"
    BREAK_REMINDER = "break_reminder"  # of an alert only: no game tells it


class Flag(IntEnum):
    NONE = 0
    GREEN = 1
    BLUE = 2
    YELLOW = 3


class SafetyCar(IntEnum):
    NONE = 0
    FULL = 1
    VIRTUAL = 2
    FORMATION = 3


class OvertakeAid(IntEnum):
    NONE = 0
    WING = 1
    ENERGY = 2


class Alongside(Enum):
    """Which sides of the driver's car have another one next to it."""

    NONE = "none"
    LEFT = "left"
    RIGHT = "right"
    BOTH = "both"


class Side(Enum):
    BOTH = "both"
    LEFT = "left"
    RIGHT = "right"


@dataclass(frozen=True)
class Signal:
    """What the game shows the driver, in words that belong to no game.

    A state comes with every packet that tells it, changed or not; a moment only when it happens.
    PENDING_PENALTIES carries the total; PIT_SPEED_MARGIN_KMH is None while the car is out of the pit lane. Any other
    state is None when the game gives a value that is not known.
    """

    topic: Topic
    value: object
    at: float


@dataclass(frozen=True)
class Alert:
    topic: Topic
    text_key: str
    priority: int
    at: float
    expires_at: float
    side: Side = Side.BOTH
    params: dict[str, object] = field(default_factory=dict)
    shown_for: float | None = None  # seconds on a screen; None while the condition behind it holds
