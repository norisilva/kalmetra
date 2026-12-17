import logging
import threading
from collections.abc import Callable
from typing import Protocol

from kalmetra.care.application.care_loop import PacketConsumer, run_care_loop
from kalmetra.care.application.packet_queue import PacketQueue

log = logging.getLogger(__name__)


class ClosingConsumer(PacketConsumer, Protocol):
    def close(self) -> None: ...


class CareLine:
    """Care on a thread of its own beside the recording, which it can neither delay nor break."""

    def __init__(self, build: Callable[[], ClosingConsumer],
                 on_failure: Callable[[Exception], object] = lambda error: None) -> None:
        self._build = build
        self._on_failure = on_failure
        self._packets = PacketQueue()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="kalmetra-care", daemon=True)
        self.offer = self._packets.offer  # the queue itself: it runs on the thread that receives the packets

    def start(self) -> None:
        try:
            self._thread.start()
        except RuntimeError as error:  # the computer is out of threads
            self._on_failure(error)

    def close(self, timeout: float = 2.0) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout)

    def _run(self) -> None:
        try:
            consumer = self._build()  # here, not in the recorder's way: making the sounds takes a moment
            try:
                run_care_loop(self._packets, consumer, self._stop)
            finally:
                consumer.close()
        except Exception as error:
            log.debug("the alerts stopped", exc_info=error)
            self._on_failure(error)
