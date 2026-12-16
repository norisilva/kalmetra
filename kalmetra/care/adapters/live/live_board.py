import asyncio
import socket
import time
from collections.abc import Callable
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from kalmetra.care.application.alert_rules import ALERT_SPECS

QUIET_MEANS_GONE_AFTER = 3.0  # the recorder says once a second that it is there
MOST_BYTES = 16_384  # a whole board is under 2 KiB


class State(Enum):
    PLAYING = "playing"
    WAITING = "waiting"  # the recorder is open and nothing comes from the game, as in a pause
    OFF = "off"
    ABSENT = "absent"  # no recorder with alerts is open, or Care was off when it opened


class LiveAlert(BaseModel):
    """Any program on this computer can send to the port, so only what the recorder could send is taken."""

    model_config = ConfigDict(allow_inf_nan=False)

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


class Board(BaseModel):
    """The alerts that hold now, the most urgent first."""

    state: State
    alerts: list[LiveAlert] = []


class _Message(Board):
    format: Literal[1]


_ABSENT = Board(state=State.ABSENT)


class LiveBoard:
    """The last board the recorder sent."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.changed = asyncio.Event()  # a new one for each change: whoever waits on the old one wakes up
        self._clock = clock
        self._board = _ABSENT
        self._received_at = clock()

    def received(self, data: bytes) -> None:
        if len(data) > MOST_BYTES:
            return
        try:
            message = _Message.model_validate_json(data)
        except ValidationError:
            return
        before = self.now()
        self._received_at = self._clock()
        self._board = Board(state=message.state, alerts=message.alerts)
        if self._board != before:
            changed, self.changed = self.changed, asyncio.Event()
            changed.set()

    def now(self) -> Board:
        return _ABSENT if self._clock() - self._received_at > QUIET_MEANS_GONE_AFTER else self._board


def board_port(port: int) -> socket.socket:
    """Where the recorder sends its board: the UDP port with the number of the API's own."""
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        receiver.bind(("127.0.0.1", port))
    except OSError:
        receiver.close()
        raise
    return receiver
