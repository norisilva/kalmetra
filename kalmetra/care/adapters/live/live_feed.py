import asyncio
import socket
import time
from collections.abc import Callable
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

QUIET_MEANS_GONE_AFTER = 3.0  # the recorder says once a second that it is there
MOST_BYTES = 16_384  # what the recorder sends is under 2 KiB


class State(Enum):
    PLAYING = "playing"
    WAITING = "waiting"  # the recorder is open and nothing comes from the game, as in a pause
    OFF = "off"
    ABSENT = "absent"  # no recorder with alerts is open, or Care was off when it opened


class FromRecorder(BaseModel):
    """What marks a message of the recorder. Each kind requires a field that no other one has."""

    format: Literal[1] = Field(exclude=True)


class LiveFeed[Told: BaseModel]:
    """The last message of one kind that the recorder sent, or `absent`, one of them, while there is none."""

    def __init__(self, absent: Told, clock: Callable[[], float] = time.monotonic) -> None:
        self.changed = asyncio.Event()  # a new one for each change: whoever waits on the old one wakes up
        self._message = type(absent)
        self._absent = absent
        self._clock = clock
        self._last = absent
        self._received_at = clock()

    def received(self, data: bytes) -> None:
        """Any program on this computer can send to the port, so what the recorder could not have sent is ignored."""
        if len(data) > MOST_BYTES:
            return
        try:
            message = self._message.model_validate_json(data)
        except ValidationError:
            return
        before = self.now()
        self._received_at = self._clock()
        self._last = message
        if message != before:
            changed, self.changed = self.changed, asyncio.Event()
            changed.set()

    def now(self) -> Told:
        return self._absent if self._clock() - self._received_at > QUIET_MEANS_GONE_AFTER else self._last


def live_port(port: int) -> socket.socket:
    """Where the recorder sends what it tells: the UDP port with the number of the API's own."""
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        receiver.bind(("127.0.0.1", port))
    except OSError:
        receiver.close()
        raise
    return receiver
