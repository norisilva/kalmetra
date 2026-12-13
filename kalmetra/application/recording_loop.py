import time
from collections.abc import Callable

from kalmetra.application.ports import FeedClosed, PacketFeed
from kalmetra.application.session_recorder import SessionRecorder


def run_recording_loop(
    feed: PacketFeed,
    recorder: SessionRecorder,
    clock: Callable[[], float] = time.monotonic,
    poll_timeout: float = 0.5,
    tick_interval: float = 1.0,
) -> None:
    next_tick = float("-inf")
    try:
        while True:
            try:
                item = feed.next_packet(poll_timeout)
            except FeedClosed:
                return
            if item is not None:
                recorder.handle(*item)
            if clock() >= next_tick:
                recorder.tick()
                next_tick = clock() + tick_interval
    finally:
        recorder.close_all()
