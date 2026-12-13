import pytest

from kalmetra.application.ports import FeedClosed
from kalmetra.application.recording_loop import run_recording_loop
from kalmetra.application.session_recorder import SessionRecorder
from kalmetra.domain.recording import EndReason
from tests.fakes import FakeClock, FakeGame, FakeSink, RecordingEvents, fake_packet


class ScriptedFeed:
    def __init__(self, items: list[tuple[float, bytes] | None], clock: FakeClock | None = None,
                 times: list[float] | None = None) -> None:
        self._items = list(items)
        self._clock = clock
        self._times = list(times or [])

    def next_packet(self, timeout: float) -> tuple[float, bytes] | None:
        if not self._items:
            raise FeedClosed
        if self._clock is not None and self._times:
            self._clock.now = self._times.pop(0)
        return self._items.pop(0)


class FailingFeed:
    def __init__(self) -> None:
        self._calls = 0

    def next_packet(self, timeout: float) -> tuple[float, bytes] | None:
        self._calls += 1
        if self._calls == 1:
            return 100.0, fake_packet(7)
        raise OSError("disk full")


def make_recorder(clock: FakeClock) -> tuple[SessionRecorder, FakeSink, RecordingEvents]:
    sink, events = FakeSink(), RecordingEvents()
    return SessionRecorder(FakeGame(), sink, events, clock=clock), sink, events


def test_loop_records_every_packet_until_the_feed_closes():
    clock = FakeClock(100.0)
    recorder, sink, _ = make_recorder(clock)
    feed = ScriptedFeed([(100.0, fake_packet(7)), None, (101.0, fake_packet(7))])

    run_recording_loop(feed, recorder, clock=clock)

    assert len(sink.writers[0].packets) == 2


def test_loop_closes_quiet_sessions_while_running():
    clock = FakeClock()
    recorder, _, events = make_recorder(clock)
    feed = ScriptedFeed([(100.0, fake_packet(7, ends_session=True)), None], clock, times=[100.0, 115.0])

    run_recording_loop(feed, recorder, clock=clock, tick_interval=0.0)

    assert events.saved[0].end_reason is EndReason.FINAL_RESULTS


def test_loop_saves_open_sessions_when_the_feed_closes():
    clock = FakeClock(100.0)
    recorder, _, events = make_recorder(clock)

    run_recording_loop(ScriptedFeed([(100.0, fake_packet(7))]), recorder, clock=clock)

    assert events.saved[0].end_reason is EndReason.SHUTDOWN


def test_open_sessions_are_saved_even_when_the_loop_fails():
    clock = FakeClock(100.0)
    recorder, _, events = make_recorder(clock)

    with pytest.raises(OSError):
        run_recording_loop(FailingFeed(), recorder, clock=clock)

    assert [s.end_reason for s in events.saved] == [EndReason.SHUTDOWN]
