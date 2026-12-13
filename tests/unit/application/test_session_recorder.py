import pytest

from kalmetra.application.session_recorder import SessionRecorder
from kalmetra.domain.recording import EndReason, SessionTimeouts
from tests.fakes import BrokenListener, FakeClock, FakeGame, FakeSink, RecordingEvents, fake_key, fake_packet

WALL_CLOCK_OFFSET = 1_700_000_000.0


@pytest.fixture
def sink() -> FakeSink:
    return FakeSink()


@pytest.fixture
def events() -> RecordingEvents:
    return RecordingEvents()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def recorder(sink, events, clock) -> SessionRecorder:
    return SessionRecorder(FakeGame(), sink, events, clock=clock)


def feed(recorder: SessionRecorder, clock: FakeClock, session_id: int, times: list[float], ends_session=False):
    """Times are seconds on the steady clock; the wall clock runs at a fixed offset from it."""
    for moment in times:
        clock.now = moment
        recorder.handle(WALL_CLOCK_OFFSET + moment, fake_packet(session_id, ends_session))


def tick_at(recorder: SessionRecorder, clock: FakeClock, moment: float) -> None:
    clock.now = moment
    recorder.tick()


def test_first_packet_of_a_session_opens_a_recording(recorder, sink, events, clock):
    feed(recorder, clock, 7, [100.0])

    assert events.started == [fake_key(7)]
    assert sink.writers[0].started_at == WALL_CLOCK_OFFSET + 100.0


def test_every_packet_of_the_session_is_written_in_order(recorder, sink):
    packets = [fake_packet(7, payload=bytes([i])) for i in range(5)]
    for i, packet in enumerate(packets):
        recorder.handle(100.0 + i, packet)

    assert sink.writers[0].packets == [(100.0 + i, p) for i, p in enumerate(packets)]


def test_packets_outside_any_session_are_counted_and_not_recorded(recorder, sink):
    recorder.handle(100.0, fake_packet(0))
    recorder.handle(101.0, fake_packet(0))

    assert sink.writers == []
    assert recorder.ignored_packets == 2


def test_session_stays_open_while_packets_keep_coming(recorder, events, clock):
    feed(recorder, clock, 7, [100.0, 105.0, 140.0])
    tick_at(recorder, clock, 150.0)

    assert events.saved == []


def test_final_results_close_the_session_after_it_goes_quiet(recorder, sink, events, clock):
    feed(recorder, clock, 7, [100.0, 101.0])
    feed(recorder, clock, 7, [102.0, 104.0, 106.0], ends_session=True)

    tick_at(recorder, clock, 115.9)
    assert events.saved == []

    tick_at(recorder, clock, 116.0)
    saved = events.saved[0]
    assert saved.end_reason is EndReason.FINAL_RESULTS
    assert saved.packet_count == 5
    assert (saved.started_at, saved.ended_at) == (WALL_CLOCK_OFFSET + 100.0, WALL_CLOCK_OFFSET + 106.0)
    assert saved.location == "fake-7-1"
    assert sink.writers[0].closed


def test_repeated_final_results_stay_in_the_same_recording(recorder, sink, clock):
    feed(recorder, clock, 7, [100.0, 103.0, 105.0], ends_session=True)
    tick_at(recorder, clock, 110.0)

    assert len(sink.writers) == 1


def test_a_new_session_closes_the_previous_one_once_it_goes_quiet(recorder, events, clock):
    feed(recorder, clock, 7, [100.0])
    feed(recorder, clock, 8, [101.0, 109.0])
    tick_at(recorder, clock, 109.0)
    assert events.saved == []

    tick_at(recorder, clock, 110.0)
    assert [(s.key.session_id, s.end_reason) for s in events.saved] == [(7, EndReason.SESSION_CHANGED)]


def test_late_packets_of_the_previous_session_stay_in_its_recording(recorder, sink, clock):
    feed(recorder, clock, 7, [100.0])
    feed(recorder, clock, 8, [101.0])
    feed(recorder, clock, 7, [102.0])
    tick_at(recorder, clock, 105.0)

    assert [len(w.packets) for w in sink.writers] == [2, 1]


def test_a_few_stray_packets_of_another_session_do_not_end_a_paused_one(sink, events, clock):
    recorder = SessionRecorder(FakeGame(SessionTimeouts(10.0, 120.0, takeover_packets=100)), sink, events, clock=clock)
    feed(recorder, clock, 7, [100.0])
    feed(recorder, clock, 8, [110.0] * 99)

    tick_at(recorder, clock, 125.0)

    assert events.saved == []


def test_silence_closes_a_session_without_final_results(recorder, events, clock):
    feed(recorder, clock, 7, [100.0, 130.0])
    tick_at(recorder, clock, 249.9)
    assert events.saved == []

    tick_at(recorder, clock, 250.0)
    assert events.saved[0].end_reason is EndReason.SILENCE


def test_a_wall_clock_jump_does_not_end_the_session(recorder, events, clock):
    clock.now = 100.0
    recorder.handle(WALL_CLOCK_OFFSET, fake_packet(7))
    recorder.handle(WALL_CLOCK_OFFSET + 3600.0, fake_packet(7))

    tick_at(recorder, clock, 101.0)

    assert events.saved == []


def test_packets_after_a_session_was_saved_go_to_a_new_part(recorder, events, clock):
    feed(recorder, clock, 7, [100.0], ends_session=True)
    tick_at(recorder, clock, 111.0)
    feed(recorder, clock, 7, [200.0])

    assert events.started == [fake_key(7), fake_key(7, part=2)]


def test_too_many_open_sessions_save_the_least_recent_one(sink, events, clock):
    recorder = SessionRecorder(FakeGame(), sink, events, clock=clock, max_open_recordings=2)
    feed(recorder, clock, 7, [100.0])
    feed(recorder, clock, 8, [101.0])
    feed(recorder, clock, 9, [102.0])

    assert [(s.key.session_id, s.end_reason) for s in events.saved] == [(7, EndReason.SESSION_CHANGED)]


def test_close_all_saves_every_open_session(recorder, events, clock):
    feed(recorder, clock, 7, [100.0])
    feed(recorder, clock, 8, [101.0])
    recorder.close_all()

    assert sorted((s.key.session_id, s.end_reason) for s in events.saved) == [
        (7, EndReason.SHUTDOWN),
        (8, EndReason.SHUTDOWN),
    ]


def test_close_all_tries_every_session_and_then_reports_the_failure(recorder, sink, events, clock):
    sink.fail_on_close_for.add(7)
    feed(recorder, clock, 7, [100.0])
    feed(recorder, clock, 8, [101.0])

    with pytest.raises(ExceptionGroup):
        recorder.close_all()

    assert [s.key.session_id for s in events.saved] == [8]
    assert all(w.closed for w in sink.writers)


def test_a_failing_listener_does_not_stop_the_recording(sink, clock):
    recorder = SessionRecorder(FakeGame(), sink, BrokenListener(), clock=clock)
    feed(recorder, clock, 7, [100.0], ends_session=True)
    tick_at(recorder, clock, 111.0)
    feed(recorder, clock, 8, [112.0])

    assert [w.closed for w in sink.writers] == [True, False]


def test_each_session_is_classified_from_its_own_packets_only(recorder, sink, events, clock):
    feed(recorder, clock, 7, [100.0, 100.5, 101.0])
    feed(recorder, clock, 8, [101.5])

    recorder.close_all()

    seen = {s.key.session_id: dict(s.details.extras)["packets"] for s in events.saved}
    assert seen == {7: "3", 8: "1"}
    assert [dict(w.details.extras)["packets"] for w in sink.writers] == ["3", "1"]


def test_a_failing_classifier_still_saves_the_recording_unclassified(sink, events, clock):
    recorder = SessionRecorder(FakeGame(classifier_fails=True), sink, events, clock=clock)
    feed(recorder, clock, 7, [100.0])

    recorder.close_all()

    assert [(s.packet_count, s.details) for s in events.saved] == [(1, None)]


def test_a_classifier_failing_on_a_packet_never_stops_the_recording(sink, events, clock):
    recorder = SessionRecorder(FakeGame(classifier_observe_fails=True), sink, events, clock=clock)
    feed(recorder, clock, 7, [100.0, 100.5, 101.0])

    recorder.close_all()

    assert [(s.packet_count, s.details) for s in events.saved] == [(3, None)]
