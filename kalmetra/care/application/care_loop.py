import threading
import time
from collections.abc import Callable
from typing import Protocol

from kalmetra.care.application.packet_queue import PacketQueue


class PacketConsumer(Protocol):
    def handle(self, received_at: float, packet: bytes) -> None: ...

    def tick(self) -> None: ...


def run_care_loop(
    packets: PacketQueue,
    consumer: PacketConsumer,
    stop: threading.Event,
    clock: Callable[[], float] = time.monotonic,
    poll_timeout: float = 0.05,
    tick_interval: float = 0.05,
) -> None:
    next_tick = float("-inf")
    while not stop.is_set():
        item = packets.next_packet(poll_timeout)
        if item is not None:
            consumer.handle(*item)
        if clock() >= next_tick:
            consumer.tick()
            next_tick = clock() + tick_interval
