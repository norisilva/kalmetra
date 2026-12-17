import json
import time
from collections.abc import Callable, Generator, Iterable, Iterator
from contextlib import AbstractContextManager
from dataclasses import fields
from typing import TypeVar

from kalmetra_sdk.errors import KalmetraApiError, KalmetraUnavailable
from kalmetra_sdk.models import AlertBoard, Json, Signals, SignalStates

Told = TypeVar("Told")

SILENCE = 35.0  # the API gives a sign of life every 15 s
LOST_ALERTS = AlertBoard("kalmetra.care.alerts.v1", "lost", ())
LOST_SIGNALS = Signals("kalmetra.care.signals.v1", "lost", SignalStates(**{
    field.name: None for field in fields(SignalStates)}), ())


def follow(connect: Callable[[], AbstractContextManager[Iterable[bytes]]], read: Callable[[Json], Told],
           lost: Told, retry_after: float) -> Generator[Told, None, None]:
    """What the API tells, as it comes; `lost` once when the connection drops, while it is tried again."""
    is_lost = False
    while True:
        try:
            with connect() as lines:
                for event in _events(lines):
                    told = _read(read, event)
                    is_lost = False
                    yield told
        except KalmetraUnavailable:
            pass
        except KalmetraApiError as refused:
            if refused.status < 500:
                raise  # asking again would not change it, as in a Kalmetra without alerts
        if not is_lost:
            is_lost = True
            yield lost
        time.sleep(retry_after)


def _events(lines: Iterable[bytes]) -> Iterator[bytes]:
    data: list[bytes] = []
    for line in lines:
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            data.append(line.removeprefix(b"data:"))
        elif not line and data:
            yield b"\n".join(data)
            data = []


def _read(read: Callable[[Json], Told], event: bytes) -> Told:
    try:
        return read(json.loads(event))
    except (ValueError, KeyError, TypeError) as failure:
        raise KalmetraUnavailable(f"another program answers there: {failure!r}") from failure
