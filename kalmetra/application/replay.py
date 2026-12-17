import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from kalmetra.application.ports import PacketSender

_NS = 1_000_000_000
_BATCH_WINDOW_NS = 500_000  # the game sends the packets of one frame in a burst
_SLEEP_THRESHOLD_SECONDS = 0.0015
_SLEEP_MARGIN_SECONDS = 0.001  # sleep wakes up to about 1 ms late on Windows


class EmptyRecording(Exception):
    pass


class SeekBeyondEnd(Exception):
    def __init__(self, duration: float) -> None:
        super().__init__(duration)
        self.duration = duration


@dataclass(frozen=True)
class ReplayPlan:
    rate: float | None = 1.0  # None sends as fast as possible
    seek: float = 0.0  # seconds of recorded time
    max_pause: float = 2.0  # seconds of real time
    loop: bool = False


@dataclass
class ReplayProgress:
    cycles: int = 0
    elapsed: float = 0.0  # seconds of real time, known once the replay ends
    largest_drift: float | None = None  # seconds between a batch and its deadline; None without deadlines


def run_replay(
    packets: Callable[[], Iterable[tuple[float, bytes]]],
    sender: PacketSender,
    plan: ReplayPlan,
    progress: ReplayProgress | None = None,
    clock: Callable[[], float] = time.perf_counter,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """`packets` gives the (received_at, packet) of the recording from its start, once per cycle."""
    progress = progress or ReplayProgress()
    started = clock()
    try:
        while plan.loop or not progress.cycles:
            _play_once(packets(), sender, plan, progress, clock, sleep)
            progress.cycles += 1
    finally:
        progress.elapsed = clock() - started


def _play_once(packets: Iterable[tuple[float, bytes]], sender: PacketSender, plan: ReplayPlan,
               progress: ReplayProgress, clock: Callable[[], float], sleep: Callable[[float], None]) -> None:
    seek_ns, max_pause_ns = plan.seek * _NS, plan.max_pause * _NS
    anchor = waited_ns = 0.0
    playing = False
    batch_ns = offset_ns = None
    for offset_ns, packet in _with_offsets(packets):
        if batch_ns is None or offset_ns - batch_ns > _BATCH_WINDOW_NS:
            if playing and plan.rate is not None:
                waited_ns += min((offset_ns - batch_ns) / plan.rate, max_pause_ns)
                drift = _rest_until(anchor + waited_ns / _NS, clock, sleep)
                progress.largest_drift = max(progress.largest_drift or 0.0, abs(drift))
            elif not playing and offset_ns >= seek_ns:
                playing, anchor = True, clock()
            batch_ns = offset_ns
        if playing:
            sender.send(packet)
    if offset_ns is None:
        raise EmptyRecording
    if not playing:
        raise SeekBeyondEnd(offset_ns / _NS)


def _with_offsets(packets: Iterable[tuple[float, bytes]]) -> Iterator[tuple[int, bytes]]:
    offset_ns, previous_ns = 0, None
    for received_at, packet in packets:
        received_ns = round(received_at * _NS)
        if previous_ns is not None:
            offset_ns += max(0, received_ns - previous_ns)  # the computer's clock may have been set back
        previous_ns = received_ns
        yield offset_ns, packet


def _rest_until(deadline: float, clock: Callable[[], float], sleep: Callable[[float], None]) -> float:
    """Returns how far from the deadline it ended, in seconds."""
    remaining = deadline - clock()
    if remaining > _SLEEP_THRESHOLD_SECONDS:
        sleep(remaining - _SLEEP_MARGIN_SECONDS)
    return clock() - deadline
