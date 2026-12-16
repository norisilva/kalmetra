import threading
import time

from kalmetra.care.application.care_line import CareLine


class Consumer:
    def __init__(self) -> None:
        self.handled: list[tuple[float, bytes]] = []
        self.ticks = 0
        self.closed_on: str | None = None

    def handle(self, received_at: float, packet: bytes) -> None:
        self.handled.append((received_at, packet))

    def tick(self) -> None:
        self.ticks += 1

    def close(self) -> None:
        self.closed_on = threading.current_thread().name


def wait_until(condition) -> None:
    deadline = time.monotonic() + 3
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.002)


def test_packets_offered_reach_the_consumer_on_a_thread_of_their_own():
    consumer = Consumer()
    line = CareLine(lambda: consumer)
    line.offer(1.0, b"before it starts")
    line.start()
    line.offer(2.0, b"after")
    wait_until(lambda: len(consumer.handled) == 2 and consumer.ticks)
    line.close()
    assert consumer.handled == [(1.0, b"before it starts"), (2.0, b"after")]
    assert consumer.closed_on == "kalmetra-care"


def test_starting_never_waits_for_the_sounds_to_be_made():
    made = threading.Event()
    line = CareLine(lambda: made.wait(3) and Consumer())
    started = time.monotonic()
    line.start()
    assert time.monotonic() - started < 0.5
    made.set()
    line.close()


def test_a_line_that_cannot_be_built_is_told_and_never_raises():
    told = []

    def broken():
        raise RuntimeError("no such game")

    line = CareLine(broken, on_failure=told.append)
    line.start()
    wait_until(lambda: told)
    line.offer(1.0, b"packet")
    line.close()
    assert [str(error) for error in told] == ["no such game"]


def test_a_thread_that_cannot_start_is_told_and_never_raises(monkeypatch):
    def no_more_threads(self):
        raise RuntimeError("can't start new thread")

    told = []
    line = CareLine(Consumer, on_failure=told.append)
    monkeypatch.setattr(threading.Thread, "start", no_more_threads)
    line.start()
    line.close()
    assert [str(error) for error in told] == ["can't start new thread"]


def test_closing_never_waits_long_for_a_stuck_consumer():
    release = threading.Event()
    consumer = Consumer()
    consumer.tick = lambda: release.wait(10)
    line = CareLine(lambda: consumer)
    line.start()
    time.sleep(0.02)
    started = time.monotonic()
    line.close(timeout=0.1)
    assert time.monotonic() - started < 1.0
    release.set()


def test_closing_a_line_never_started_does_nothing():
    CareLine(Consumer).close()
