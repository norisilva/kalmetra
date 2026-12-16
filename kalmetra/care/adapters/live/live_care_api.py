import asyncio
import socket
import time
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager

from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from kalmetra.care.adapters.live.live_board import AlertStats, Board, live_board, live_sound
from kalmetra.care.adapters.live.live_feed import LiveFeed
from kalmetra.care.adapters.live.live_signals import Signals, live_signals

LOOK_EVERY = 1.0  # a recorder that went quiet sends nothing that would wake the stream
SIGN_OF_LIFE_EVERY = 15.0


def _stream_of(told: type[BaseModel]) -> dict[int, dict[str, object]]:
    return {200: {"description": f"Server-sent events: each `data:` line is one `{told.__name__}`, sent when a program "
                                 "connects and on each change, with a `: still here` line every 15 seconds.",
                  "content": {"text/event-stream": {"schema": {"type": "string"}}}}}


class _Receiver(asyncio.DatagramProtocol):
    def __init__(self, feeds: Iterable[LiveFeed]) -> None:
        self._feeds = feeds

    def datagram_received(self, data: bytes, address: object) -> None:
        for feed in self._feeds:
            feed.received(data)


class LiveCareApi:
    """`on_watched(True)` when somebody starts to follow a stream, `on_watched(False)` when nobody does any more."""

    def __init__(self, port: socket.socket | None, on_watched: Callable[[bool], object] = lambda watched: None) -> None:
        self._port = port
        self._on_watched = on_watched
        self._alerts = live_board()
        self._signals = live_signals()
        self._sound = live_sound()
        self._followers = 0

    def router(self) -> APIRouter:
        router = APIRouter(lifespan=self._receiving)

        @router.get("/alerts")
        async def alerts(response: Response) -> Board:
            """The alerts showing now."""
            response.headers["Cache-Control"] = "no-store"
            return self._alerts.now()

        @router.get("/alerts/stream", response_class=StreamingResponse, responses=_stream_of(Board))
        async def alerts_stream() -> StreamingResponse:
            """The alerts showing now, and again on each change, as server-sent events."""
            return self._stream(self._alerts)

        @router.get("/alerts/stats")
        async def alerts_stats(response: Response) -> AlertStats:
            """What became of the sounds of the alerts in the recording that is open."""
            response.headers["Cache-Control"] = "no-store"
            return self._sound.now()

        @router.get("/signals")
        async def signals(response: Response) -> Signals:
            """What the game shows the driver now."""
            response.headers["Cache-Control"] = "no-store"
            return self._signals.now()

        @router.get("/signals/stream", response_class=StreamingResponse, responses=_stream_of(Signals))
        async def signals_stream() -> StreamingResponse:
            """What the game shows the driver now, and again on each change, as server-sent events."""
            return self._stream(self._signals)

        return router

    @asynccontextmanager
    async def _receiving(self, app: object) -> AsyncIterator[None]:
        if self._port is None:
            yield
            return
        feeds = (self._alerts, self._signals, self._sound)
        transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
            lambda: _Receiver(feeds), sock=self._port)
        try:
            yield
        finally:
            transport.close()

    def _stream(self, feed: LiveFeed) -> StreamingResponse:
        return StreamingResponse(self._events(feed), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store"})

    async def _events(self, feed: LiveFeed) -> AsyncIterator[str]:
        self._follow(1)
        try:
            sent, sent_at = None, time.monotonic()
            while True:
                changed = feed.changed  # taken before looking, so no change is missed in between
                told = feed.now()
                if told != sent:
                    yield f"data: {told.model_dump_json(by_alias=True)}\n\n"
                    sent, sent_at = told, time.monotonic()
                elif time.monotonic() - sent_at >= SIGN_OF_LIFE_EVERY:
                    yield ": still here\n\n"
                    sent_at = time.monotonic()
                try:
                    await asyncio.wait_for(changed.wait(), LOOK_EVERY)
                except TimeoutError:
                    pass
        finally:
            self._follow(-1)

    def _follow(self, change: int) -> None:
        before, self._followers = self._followers, self._followers + change
        if bool(before) != bool(self._followers):
            self._on_watched(bool(self._followers))
