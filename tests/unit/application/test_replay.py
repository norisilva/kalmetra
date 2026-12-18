import math

import pytest

from kalmetra.application.replay import EmptyRecording, ReplayPlan, ReplayProgress, SeekBeyondEnd, run_replay


class FakeTime:
    """A clock that only moves when somebody sleeps or sends."""

    def __init__(self, oversleep: float = 0.0, send_cost: float = 0.0) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []
        self.sent: list[tuple[float, bytes]] = []
        self._oversleep = oversleep
        self._send_cost = send_cost

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        assert seconds > 0
        self.sleeps.append(seconds)
        self.now += seconds + self._oversleep

    def send(self, packet: bytes) -> None:
        self.sent.append((self.now - 1000.0, packet))
        self.now += self._send_cost

    @property
    def packets(self) -> list[bytes]:
        return [packet for _, packet in self.sent]

    @property
    def times(self) -> list[float]:
        return [at for at, _ in self.sent]


def play(times: list[float], plan: ReplayPlan = ReplayPlan(), time: FakeTime | None = None,
         progress: ReplayProgress | None = None) -> FakeTime:
    time = time or FakeTime()
    recording = [(at, bytes([i % 256])) for i, at in enumerate(times)]
    run_replay(lambda: iter(recording), time, plan, progress, time.clock, time.sleep)
    return time


def test_packets_leave_at_the_pace_they_were_recorded():
    assert play([50.0, 50.1, 50.3]).times == pytest.approx([0.0, 0.1, 0.3], abs=0.0011)


def test_rate_speeds_the_pace_up_or_slows_it_down():
    assert play([0.0, 1.0], ReplayPlan(rate=4.0)).times == pytest.approx([0.0, 0.25], abs=0.0011)
    assert play([0.0, 1.0], ReplayPlan(rate=0.5)).times == pytest.approx([0.0, 2.0], abs=0.0011)


def test_errors_of_sleep_and_sending_never_add_up():
    frames = [i / 60 for i in range(6000)]

    late = [at - frame for at, frame in zip(play(frames, time=FakeTime(0.0013, 0.0002)).times, frames)]

    assert max(late) < 0.002 and min(late) > -0.0016


def test_a_late_batch_leaves_at_once_and_the_next_ones_catch_up():
    time = FakeTime(send_cost=0.05)

    play([0.0, 0.01, 0.02, 0.5], time=time)

    assert time.times == pytest.approx([0.0, 0.05, 0.10, 0.5], abs=0.0011)
    assert len(time.sleeps) == 1


def test_a_rest_below_the_sleep_threshold_is_not_slept():
    assert play([0.0, 0.0014]).sleeps == []


def test_packets_up_to_half_a_millisecond_from_the_first_leave_together():
    time = play([0.0, 0.00025, 0.0005, 0.01])

    assert time.times[:3] == [0.0, 0.0, 0.0]
    assert len(time.sleeps) == 1


def test_a_batch_does_not_stretch_by_packets_close_to_each_other():
    time = play([i * 0.0004 for i in range(100)])

    assert time.times[-1] == pytest.approx(99 * 0.0004, abs=0.002)


def test_a_receive_time_that_goes_back_neither_waits_nor_costs_time():
    assert play([100.0, 100.1, 40.0, 40.1]).times == pytest.approx([0.0, 0.1, 0.1, 0.2], abs=0.0011)


def test_long_pauses_are_cut_to_the_longest_allowed_in_real_time():
    assert play([0.0, 1106.0, 1107.0]).times == pytest.approx([0.0, 2.0, 3.0], abs=0.0011)
    assert play([0.0, 10.0], ReplayPlan(rate=10.0, max_pause=0.5)).times == pytest.approx([0.0, 0.5], abs=0.0011)


def test_no_pause_allowed_never_sleeps():
    assert play([0.0, 5.0, 10.0], ReplayPlan(max_pause=0.0)).sleeps == []


def test_as_fast_as_possible_never_sleeps_and_keeps_the_order():
    time = play([0.0, 5.0, 3.0, 10.0], ReplayPlan(rate=None))

    assert time.sleeps == []
    assert time.packets == [b"\0", b"\1", b"\2", b"\3"]


def test_seek_starts_at_the_first_packet_from_that_moment_without_waiting_for_it():
    time = play([100.0, 110.0, 120.0, 121.0], ReplayPlan(seek=15.0))

    assert time.packets == [b"\2", b"\3"]
    assert time.times == pytest.approx([0.0, 1.0], abs=0.0011)


def test_seek_into_a_batch_starts_at_the_next_one():
    assert play([0.0, 1.0, 1.0004, 2.0], ReplayPlan(seek=1.0002)).packets == [b"\3"]
    assert play([0.0, 1.0, 1.0004, 2.0], ReplayPlan(seek=1.0)).packets == [b"\1", b"\2", b"\3"]


def test_seek_into_the_last_batch_has_nothing_to_send():
    with pytest.raises(SeekBeyondEnd):
        play([0.0, 1.0, 1.0004], ReplayPlan(seek=1.0002))


def test_seek_counts_the_recorded_time_not_the_cut_pauses():
    assert play([0.0, 100.0, 200.0], ReplayPlan(seek=100.0, max_pause=1.0)).packets == [b"\1", b"\2"]


def test_seek_to_the_very_end_sends_the_last_packet():
    assert play([0.0, 10.0], ReplayPlan(seek=10.0)).packets == [b"\1"]


def test_seek_beyond_the_end_sends_nothing_and_tells_the_duration():
    time = FakeTime()

    with pytest.raises(SeekBeyondEnd) as refused:
        play([50.0, 60.0], ReplayPlan(seek=10.5), time)

    assert refused.value.duration == pytest.approx(10.0)
    assert time.sent == []


@pytest.mark.parametrize("loop", [False, True])
def test_a_recording_without_packets_is_refused(loop):
    with pytest.raises(EmptyRecording):
        play([], ReplayPlan(loop=loop))


def test_loop_starts_over_from_the_seek_point_with_a_new_anchor_until_interrupted():
    class Interrupted(FakeTime):
        def send(self, packet: bytes) -> None:
            if len(self.sent) == 6:
                raise KeyboardInterrupt
            super().send(packet)

    time, progress = Interrupted(), ReplayProgress()
    with pytest.raises(KeyboardInterrupt):
        play([0.0, 5.0, 6.0], ReplayPlan(seek=5.0, loop=True), time, progress)

    assert progress.cycles == 3
    assert progress.elapsed == pytest.approx(3.0, abs=0.0031)

    assert time.packets == [b"\1", b"\2"] * 3
    assert time.times == pytest.approx([0.0, 1.0, 1.0, 2.0, 2.0, 3.0], abs=0.0031)


def test_the_longest_pause_may_be_unlimited():
    assert play([0.0, 500.0], ReplayPlan(max_pause=math.inf)).times == pytest.approx([0.0, 500.0], abs=0.0011)


def test_progress_tells_the_cycles_the_real_time_and_the_largest_drift():
    progress = ReplayProgress()

    play([0.0, 0.01, 1.0], time=FakeTime(send_cost=0.05), progress=progress)

    assert progress.cycles == 1
    assert progress.elapsed == pytest.approx(1.05, abs=0.002)
    assert progress.largest_drift == pytest.approx(0.04, abs=0.0001)


def test_as_fast_as_possible_has_no_schedule_to_drift_from():
    progress = ReplayProgress()

    play([0.0, 0.01, 1.0], ReplayPlan(rate=None), FakeTime(send_cost=0.05), progress)

    assert progress.largest_drift is None
