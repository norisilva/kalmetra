import asyncio
import socket
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse

from kalmetra.care.adapters.live.live_board import Board, LiveBoard

LOOK_EVERY = 1.0  # a recorder that went quiet sends nothing that would wake the stream
SIGN_OF_LIFE_EVERY = 15.0


class _Receiver(asyncio.DatagramProtocol):
    def __init__(self, live: LiveBoard) -> None:
        self._live = live

    def datagram_received(self, data: bytes, address: object) -> None:
        self._live.received(data)


class LiveAlertsApi:
    """`on_watched(True)` when somebody starts to follow the alerts, `on_watched(False)` when nobody does any more."""

    def __init__(self, port: socket.socket | None, on_watched: Callable[[bool], object] = lambda watched: None) -> None:
        self._port = port
        self._on_watched = on_watched
        self._live = LiveBoard()
        self._followers = 0

    def router(self) -> APIRouter:
        router = APIRouter(prefix="/alerts", lifespan=self._receiving)

        @router.get("")
        async def current(response: Response) -> Board:
            """The alerts showing now."""
            response.headers["Cache-Control"] = "no-store"
            return self._live.now()

        @router.get("/stream", response_class=StreamingResponse, responses={200: {
                "description": "Server-sent events: each `data:` line is one `Board`, sent when it changes and when a "
                               "program connects, with a `: still here` line every 15 seconds.",
                "content": {"text/event-stream": {"schema": {"type": "string"}}}}})
        async def stream() -> StreamingResponse:
            """The alerts showing now, and again on each change, as server-sent events."""
            return StreamingResponse(self._boards(), media_type="text/event-stream",
                                     headers={"Cache-Control": "no-store"})

        return router

    @asynccontextmanager
    async def _receiving(self, app: object) -> AsyncIterator[None]:
        if self._port is None:
            yield
            return
        loop = asyncio.get_running_loop()
        transport, _ = await loop.create_datagram_endpoint(lambda: _Receiver(self._live), sock=self._port)
        try:
            yield
        finally:
            transport.close()

    async def _boards(self) -> AsyncIterator[str]:
        self._follow(1)
        try:
            sent, sent_at = None, time.monotonic()
            while True:
                changed = self._live.changed  # taken before looking, so no change is missed in between
                board = self._live.now()
                if board != sent:
                    yield f"data: {board.model_dump_json(by_alias=True)}\n\n"
                    sent, sent_at = board, time.monotonic()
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
