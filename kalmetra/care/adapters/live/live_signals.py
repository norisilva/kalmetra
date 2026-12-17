import time
from collections.abc import Callable
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from kalmetra.care.adapters.live import signal_words
from kalmetra.care.adapters.live.live_feed import FromRecorder, LiveFeed, State
from kalmetra.care.domain import alerts

SIGNALS_CONTRACT = "kalmetra.care.signals.v1"  # inside v1 fields and words are only added, never renamed or taken out


def _words(name: str, values: type[Enum]) -> type[Enum]:
    return Enum(name, {value.name: signal_words.word_of(value) for value in values}, module=__name__)


Flag = _words("Flag", alerts.Flag)
SafetyCar = _words("SafetyCar", alerts.SafetyCar)
OvertakeAid = _words("OvertakeAid", alerts.OvertakeAid)
Alongside = _words("Alongside", alerts.Alongside)
MomentName = Enum("MomentName", {name.upper(): name for name in signal_words.MOMENTS.values()}, module=__name__)


class SignalStates(BaseModel):
    """What the game shows the driver now. Empty: not known, as in a pause or before the game tells it."""

    model_config = ConfigDict(strict=True, json_schema_serialization_defaults_required=True)

    flag: Flag | None = Field(None, description="The flag shown to the driver.")
    safety_car: SafetyCar | None = None
    in_pit_lane: bool | None = None
    pit_limiter: bool | None = None
    pit_speed_margin_kmh: int | None = Field(
        None, description="How far over the pit lane speed limit the car is; below zero when under it."
                          " Empty out of the pit lane. Changes at most about 20 times a second.")
    pending_penalties: int | None = Field(None, ge=0, description="Penalties still to be served in the pits.")
    track_limit_warnings: int | None = Field(None, ge=0)
    lap_invalid: bool | None = None
    overtake_aid: OvertakeAid | None = Field(
        None, description="The aid available now: `wing` is the movable rear wing, `energy` the extra electric power.")
    car_alongside: Alongside | None = Field(None, description="Which sides of the car have another one next to it.")
    driving: bool | None = Field(
        None, description="On the track or in the pit lane; not in the garage, nor once the car stops after the race.")


class Moment(BaseModel):
    """Something that happened in the last 5 seconds."""

    model_config = ConfigDict(allow_inf_nan=False, json_schema_serialization_defaults_required=True)

    id: int = Field(ge=0)
    moment: MomentName
    at: float = Field(ge=0, le=1e11)
    params: dict[Literal["count"], int] = {}


class Signals(BaseModel):
    """What the game shows the driver, before any rule of the alerts."""

    model_config = ConfigDict(populate_by_name=True, json_schema_serialization_defaults_required=True)

    contract: Literal["kalmetra.care.signals.v1"] = Field(SIGNALS_CONTRACT, alias="schema")
    state: State
    signals: SignalStates = SignalStates()
    moments: list[Moment] = []


class _SignalsSent(Signals, FromRecorder):
    signals: SignalStates
    moments: list[Moment]


def live_signals(clock: Callable[[], float] = time.monotonic) -> LiveFeed[Signals]:
    return LiveFeed(_SignalsSent(format=1, state=State.ABSENT, signals=SignalStates(), moments=[]), clock)
