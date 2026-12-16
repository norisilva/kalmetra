import time
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from kalmetra.care.adapters.live.live_feed import FromRecorder, LiveFeed, State
from kalmetra.care.application.alert_rules import ALERT_SPECS

ALERTS_CONTRACT = "kalmetra.care.alerts.v1"  # inside v1 fields and alerts are only added, never renamed or taken out


class LiveAlert(BaseModel):
    """An alert that is showing now."""

    model_config = ConfigDict(allow_inf_nan=False, json_schema_serialization_defaults_required=True)

    id: int = Field(ge=0)
    alert: str
    priority: int
    side: Literal["both", "left", "right"]
    at: float = Field(ge=0, le=1e11)
    params: dict[Literal["count"], int] = {}

    @field_validator("alert")
    @classmethod
    def _known(cls, alert: str) -> str:
        if alert not in ALERT_SPECS:
            raise ValueError(alert)
        return alert

    def model_post_init(self, context: object) -> None:
        if self.priority != ALERT_SPECS[self.alert].priority:
            raise ValueError("priority")

    @computed_field
    @property
    def text_key(self) -> str:
        """The key of its text in the language files, which `GET /v1/locales/{language}` serves."""
        return f"care.alert.{self.alert}"


class Board(BaseModel):
    """The alerts showing now, the most urgent first."""

    model_config = ConfigDict(populate_by_name=True, json_schema_serialization_defaults_required=True)

    contract: Literal["kalmetra.care.alerts.v1"] = Field(ALERTS_CONTRACT, alias="schema")
    state: State
    alerts: list[LiveAlert] = []


class _BoardSent(Board, FromRecorder):
    alerts: list[LiveAlert]


class SoundCounts(BaseModel):
    """What became of the sound of each alert since the recording opened."""

    played: int
    expired: int = Field(description="Too late to be of use when its turn came.")
    queue_full: int
    muted: int = Field(description="The sound was turned off.")
    no_output: int = Field(description="There was no sound output to play it.")


class AlertStats(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    state: State
    sound: SoundCounts | None = Field(None, description="Empty when no recording with sound is open.")


class _StatsSent(AlertStats, FromRecorder):
    sound: SoundCounts | None


def live_board(clock: Callable[[], float] = time.monotonic) -> LiveFeed[Board]:
    return LiveFeed(_BoardSent(format=1, state=State.ABSENT, alerts=[]), clock)


def live_sound(clock: Callable[[], float] = time.monotonic) -> LiveFeed[AlertStats]:
    return LiveFeed(_StatsSent(format=1, state=State.ABSENT, sound=None), clock)
