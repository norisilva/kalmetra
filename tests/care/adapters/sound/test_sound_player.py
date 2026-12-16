import threading
import time

from kalmetra.care.adapters.sound.audio_output import OpenedOutput, OutputChanged, SoundLibraryMissing, SoundUnavailable
from kalmetra.care.adapters.sound.playback_log import Outcome
from kalmetra.care.adapters.sound.sound_player import GAP, SoundPlayer
from tests.care.adapters.sound.fakes import FakeOutput, an_alert


HEADSET = OpenedOutput("Headset", 0.02)


def wait_until(condition, timeout: float = 3.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.002)


def a_sound(mark: bytes) -> bytes:
    return mark * 1000


def run(player: SoundPlayer, until) -> None:
    player.start()
    try:
        wait_until(until)
    finally:
        player.close()


def test_with_nothing_to_play_it_keeps_the_output_awake():
    output = FakeOutput()
    run(SoundPlayer(output), until=lambda: output.idled > 3)
    assert output.written == []
    assert output.opened == output.closed == 1


def test_sounds_play_whole_by_urgency_with_the_gap_between_them():
    output = FakeOutput()
    player = SoundPlayer(output, clock=lambda: 100.0)
    first, second = a_sound(b"\x02"), a_sound(b"\x01")
    player.play(second, an_alert("rule", 5))
    player.play(first, an_alert("start", 1))
    run(player, until=lambda: output.idled)
    assert output.written == [first + GAP, second + GAP]


def test_a_sound_asked_for_while_idle_does_not_wait_for_the_next_look():
    output = FakeOutput()
    player = SoundPlayer(output, idle_wait=30.0)
    player.start()
    wait_until(lambda: output.idled)
    time.sleep(0.02)
    now = time.time()
    player.play(a_sound(b"\x01"), an_alert(at=now))
    wait_until(lambda: output.written, timeout=1.0)
    player.close()


def test_a_played_sound_is_logged_with_when_it_began_not_when_it_ended():
    now = [100.02]
    output = FakeOutput(step=lambda: now.__setitem__(0, now[0] + 0.4))
    player = SoundPlayer(output, clock=lambda: now[0])
    player.play(a_sound(b"\x01"), an_alert(at=100.0))
    run(player, until=lambda: output.idled)
    (event,) = player.log.latest()
    assert event.outcome is Outcome.PLAYED
    assert abs(event.waited - 0.02) < 1e-6


def test_a_late_alert_is_never_played():
    output = FakeOutput()
    player = SoundPlayer(output, clock=lambda: 100.0)
    player.play(a_sound(b"\x01"), an_alert(at=90.0))
    run(player, until=lambda: output.idled)
    assert output.written == []
    assert player.log.counts()[Outcome.EXPIRED] == 1


def test_switched_off_it_only_counts():
    output = FakeOutput()
    player = SoundPlayer(output, clock=lambda: 100.0)
    player.enabled = False
    player.play(a_sound(b"\x01"), an_alert())
    run(player, until=lambda: output.idled)
    assert output.written == []
    assert player.log.counts()[Outcome.MUTED] == 1


def test_a_full_queue_is_counted():
    player = SoundPlayer(FakeOutput(), clock=lambda: 100.0)
    for _ in range(9):
        player.play(b"", an_alert())
    assert player.log.counts()[Outcome.QUEUE_FULL] == 1


def test_a_lost_output_is_told_once_and_so_is_its_return():
    output, told = FakeOutput(), []
    player = SoundPlayer(output, clock=lambda: 100.0, retry_after=0.05, on_opened=told.append, on_lost=told.append)
    player.start()
    wait_until(lambda: output.idled)
    output.may_open.clear()
    output.open_errors = [SoundUnavailable("gone"), SoundUnavailable("gone")]
    output.write_errors = [SoundUnavailable("unplugged")]
    wait_until(lambda: output.closed and player.opened is None)
    player.play(a_sound(b"\x01"), an_alert())
    output.may_open.set()
    wait_until(lambda: output.opened == 2)
    before = output.idled
    wait_until(lambda: output.idled > before)
    player.play(a_sound(b"\x02"), an_alert())
    wait_until(lambda: b"\x02" in b"".join(output.written))
    player.close()
    assert [str(event) for event in told] == [str(HEADSET), "unplugged", str(HEADSET)]
    assert b"\x01" not in b"".join(output.written)
    assert player.log.counts()[Outcome.NO_OUTPUT] == 1


def test_without_the_library_it_gives_up_at_once_and_says_why_once():
    output = FakeOutput(open_errors=[SoundLibraryMissing("no sounddevice")])
    told = []
    player = SoundPlayer(output, clock=lambda: 100.0, retry_after=0.01, on_lost=told.append)
    player.start()
    wait_until(lambda: not player.running)
    player.play(b"", an_alert())
    player.close()
    assert output.opened == 0
    assert [type(error) for error in told] == [SoundLibraryMissing]
    assert player.log.counts()[Outcome.NO_OUTPUT] == 1


def test_the_sound_an_output_was_lost_on_and_those_behind_it_are_counted():
    output = FakeOutput()
    output.write_errors = [SoundUnavailable("unplugged")]
    player = SoundPlayer(output, clock=lambda: 100.0, retry_after=60.0)
    for _ in range(3):
        player.play(a_sound(b"\x01"), an_alert())
    run(player, until=lambda: output.closed)
    assert player.log.counts()[Outcome.NO_OUTPUT] == 3


def test_without_the_library_the_sounds_already_waiting_are_counted():
    player = SoundPlayer(FakeOutput(open_errors=[SoundLibraryMissing("no sounddevice")]), clock=lambda: 100.0)
    player.play(a_sound(b"\x01"), an_alert())
    run(player, until=lambda: not player.running)
    assert player.log.counts()[Outcome.NO_OUTPUT] == 1


def test_an_output_that_opens_and_never_plays_is_told_once():
    output, told = FakeOutput(), []
    output.write_errors = [SoundUnavailable("stuck")] * 5
    player = SoundPlayer(output, retry_after=0.001, on_opened=told.append, on_lost=told.append)
    run(player, until=lambda: len(told) == 2)
    assert output.opened == 6
    assert [str(event) for event in told] == ["stuck", str(HEADSET)]


def test_an_output_that_only_fails_once_it_is_written_to_is_told_once():
    output, told = FakeOutput(), []
    output.idle_writes = False
    output.write_errors = [SoundUnavailable("stuck")] * 3
    player = SoundPlayer(output, clock=lambda: 100.0, retry_after=0.001, on_lost=told.append)
    player.start()
    for opened in (1, 2, 3):
        wait_until(lambda: output.opened == opened and player.opened)
        player.play(a_sound(b"\x01"), an_alert())
        wait_until(lambda: output.closed == opened)
    player.close()
    assert len(told) == 1


def test_a_new_default_output_is_opened_at_once_and_told_as_one():
    output, told = FakeOutput(), []
    player = SoundPlayer(output, retry_after=60.0, on_opened=told.append, on_lost=told.append)
    player.start()
    wait_until(lambda: told)
    output.write_errors = [OutputChanged("a new default")]
    wait_until(lambda: len(told) == 2)
    player.close()
    assert told == [HEADSET, HEADSET]
    assert output.opened == 2


def test_an_error_while_telling_never_stops_the_sound():
    def broken(_):
        raise RuntimeError("console bug")

    output = FakeOutput()
    run(SoundPlayer(output, on_opened=broken), until=lambda: output.idled > 3)
    assert output.opened == 1


def test_switching_off_silences_what_was_waiting():
    output = FakeOutput()
    player = SoundPlayer(output, clock=lambda: 100.0)
    player.play(a_sound(b"\x01"), an_alert())
    player.enabled = False
    run(player, until=lambda: output.idled)
    assert output.written == []
    assert player.log.counts()[Outcome.MUTED] == 1


def test_an_unexpected_failure_of_the_output_is_treated_as_a_lost_output():
    output = FakeOutput()
    output.write_errors = [ValueError("driver bug")]
    player = SoundPlayer(output, clock=lambda: 100.0, retry_after=0.01)
    player.start()
    wait_until(lambda: output.opened == 2 and output.idled)
    player.close()


def test_it_closes_in_time_with_sounds_waiting_or_the_output_away():
    for output in (FakeOutput(step=lambda: time.sleep(0.3)), FakeOutput(open_errors=[SoundUnavailable("none")])):
        player = SoundPlayer(output, clock=lambda: 100.0, retry_after=60.0)
        for _ in range(8):
            player.play(a_sound(b"\x01"), an_alert())
        player.start()
        time.sleep(0.05)
        started = time.monotonic()
        player.close()
        assert time.monotonic() - started < 1.0
        assert not player.running


def test_closing_never_waits_for_an_output_that_hangs():
    released = threading.Event()
    output = FakeOutput(step=lambda: released.wait(10))
    player = SoundPlayer(output, clock=lambda: 100.0)
    player.play(a_sound(b"\x01"), an_alert())
    player.start()
    wait_until(lambda: output.written)
    started = time.monotonic()
    player.close(timeout=0.1)
    assert time.monotonic() - started < 1.0
    assert output.abandoned == 1
    released.set()


def test_closing_before_starting_does_nothing():
    SoundPlayer(FakeOutput()).close()
