import threading

from kalmetra.care.application.care_loop import run_care_loop
from kalmetra.care.application.packet_queue import PacketQueue


class Announcer:
    def __init__(self, stop: threading.Event, stop_after_packets: int = 2) -> None:
        self.packets: list[tuple[float, bytes]] = []
        self.ticks = 0
        self._stop = stop
        self._stop_after = stop_after_packets

    def handle(self, received_at: float, packet: bytes) -> None:
        self.packets.append((received_at, packet))
        if len(self.packets) >= self._stop_after:
            self._stop.set()

    def tick(self) -> None:
        self.ticks += 1


def test_every_packet_reaches_the_announcer_in_order_and_the_loop_ends_when_told_to():
    stop = threading.Event()
    queue, announcer = PacketQueue(capacity=8), Announcer(stop)
    queue.offer(1.0, b"a")
    queue.offer(2.0, b"b")

    run_care_loop(queue, announcer, stop, poll_timeout=0.01)

    assert announcer.packets == [(1.0, b"a"), (2.0, b"b")]


def test_the_announcer_is_ticked_even_when_no_packet_comes():
    stop = threading.Event()
    now = [0.0]
    announcer = Announcer(stop, stop_after_packets=99)

    def clock() -> float:
        now[0] += 0.06
        if now[0] > 0.5:
            stop.set()
        return now[0]

    run_care_loop(PacketQueue(capacity=2), announcer, stop, clock=clock, poll_timeout=0.001, tick_interval=0.1)

    assert announcer.ticks >= 3
