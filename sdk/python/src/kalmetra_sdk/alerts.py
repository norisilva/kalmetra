import json
import time
from collections.abc import Callable, Generator, Iterable, Iterator
from contextlib import AbstractContextManager

from kalmetra_sdk.errors import KalmetraApiError, KalmetraUnavailable
from kalmetra_sdk.models import AlertBoard

CONTRACT = "kalmetra.care.alerts.v1"
SILENCE = 35.0  # the API gives a sign of life every 15 s
LOST = AlertBoard(CONTRACT, "lost", ())


def follow(connect: Callable[[], AbstractContextManager[Iterable[bytes]]],
           retry_after: float) -> Generator[AlertBoard, None, None]:
    """Each board as it comes; `LOST` once when the connection drops, while it is tried again."""
    lost = False
    while True:
        try:
            with connect() as lines:
                for board in _boards(lines):
                    lost = False
                    yield board
        except KalmetraUnavailable:
            pass
        except KalmetraApiError as refused:
            if refused.status < 500:
                raise  # asking again would not change it, as in a Kalmetra without alerts
        if not lost:
            lost = True
            yield LOST
        time.sleep(retry_after)


def _boards(lines: Iterable[bytes]) -> Iterator[AlertBoard]:
    data: list[bytes] = []
    for line in lines:
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            data.append(line.removeprefix(b"data:"))
        elif not line and data:
            yield _board(b"\n".join(data))
            data = []


def _board(text: bytes) -> AlertBoard:
    try:
        return AlertBoard.from_json(json.loads(text))
    except (ValueError, KeyError, TypeError) as failure:
        raise KalmetraUnavailable(f"another program answers there: {failure!r}") from failure
