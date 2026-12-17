import contextlib
import random
import re
import socket
from pathlib import Path

import pytest

from kalmetra.adapters.inbound.cli.arguments import parse_command
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.adapters.inbound.cli.replay_command import ReplayOptions, add_replay_command
from kalmetra.adapters.outbound.f1pcap.recording_files import F1pcapRecordingSink
from kalmetra.application.replay import ReplayPlan, run_replay
from kalmetra.domain.recording import RecordingKey
from kalmetra.i18n.translator import load_translator
from kalmetra.main import main, replay

PACKETS = [bytes([i]) * (30 + i) for i in range(40)]


def parse(*arguments: str) -> ReplayOptions:
    return parse_command(["replay", *arguments], load_translator("en"), ["f1_25"], [add_replay_command])


def saved(directory: Path, packets: list[bytes] = PACKETS) -> Path:
    writer = F1pcapRecordingSink(directory).open(RecordingKey("another_game", 1, "1"), 1_765_000_000.0)
    for i, packet in enumerate(packets):
        writer.write(1_765_000_000.0 + i / 60, packet)
    return Path(writer.close())


@contextlib.contextmanager
def consumer():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.settimeout(2.0)
        yield receiver


def run(recording: Path, *targets: tuple[str, int], plan: ReplayPlan = ReplayPlan(rate=None), **extra):
    lines: list[str] = []
    options = ReplayOptions(recording, targets or (("127.0.0.1", 9),), plan)
    return replay(options, ConsoleReporter(load_translator("en"), lines.append), **extra), lines


def test_defaults_play_once_at_recorded_speed_to_the_usual_port():
    assert parse("a.f1pcap") == ReplayOptions(Path("a.f1pcap"), (("127.0.0.1", 20777),),
                                              ReplayPlan(rate=1.0, seek=0.0, max_pause=2.0, loop=False))


def test_every_option_reaches_the_plan():
    options = parse("a.f1pcap", "--target", "127.0.0.1:1", "--target", "overlay:65535", "--rate", "2.5", "--loop",
                    "--seek", "30", "--max-pause", "0")

    assert options.targets == (("127.0.0.1", 1), ("overlay", 65535))
    assert options.plan == ReplayPlan(rate=2.5, seek=30.0, max_pause=0.0, loop=True)


@pytest.mark.parametrize("text", ["max", "MAX", "Max"])
def test_the_highest_rate_is_asked_by_name(text):
    assert parse("a.f1pcap", "--rate", text).plan.rate is None


@pytest.mark.parametrize("arguments", [
    [], *(["a.f1pcap", "--target", text] for text in
          ("", "127.0.0.1", ":20777", " :20777", "host:", "host:0", "host:65536", "host:-1", "host:1.5", "host:x",
           "::1:20777", "0.0.0.0:20777")),
    *(["a.f1pcap", "--rate", text] for text in ("0", "-1", "nan", "inf", "1e999", "fast", "")),
    *(["a.f1pcap", option, text] for option in ("--seek", "--max-pause") for text in ("-0.1", "nan", "inf", "x")),
])
def test_invalid_arguments_stop_with_a_message(arguments, capsys):
    with pytest.raises(SystemExit) as stopped:
        parse(*arguments)

    assert stopped.value.code == 2
    assert "error:" in capsys.readouterr().err


def test_a_recording_of_any_game_arrives_byte_by_byte_and_the_command_ends_well(tmp_path):
    with consumer() as first, consumer() as second:
        code, lines = run(saved(tmp_path), first.getsockname(), second.getsockname())

        assert [first.recv(4096) for _ in PACKETS] == PACKETS
        assert [second.recv(4096) for _ in PACKETS] == PACKETS
    assert code == 0
    assert lines[-1].startswith("Replay finished. Packets sent: 40. Complete cycles: 1. Time: ")
    assert "drift" not in lines[-1]


def test_a_paced_replay_also_tells_the_largest_drift(tmp_path):
    _, lines = run(saved(tmp_path, PACKETS[:3]), plan=ReplayPlan(rate=2.0))

    assert re.search(r"Largest drift: \d+\.\d ms\.$", lines[-1])


def test_main_runs_the_command(tmp_path):
    with consumer() as receiver:
        port = receiver.getsockname()[1]

        assert main(["replay", str(saved(tmp_path)), "--target", f"127.0.0.1:{port}", "--rate", "max"]) == 0
        assert [receiver.recv(4096) for _ in PACKETS] == PACKETS


def test_a_missing_file_is_reported(tmp_path):
    assert run(tmp_path / "gone.f1pcap") == (1, ["There is no file gone.f1pcap."])


@pytest.mark.parametrize("content", [b"", b"F1UDP\0"])
def test_a_file_without_packets_is_reported(tmp_path, content):
    path = tmp_path / "other.f1pcap"
    path.write_bytes(content)

    code, lines = run(path)

    assert code == 1 and lines[-1] == "There are no packets in other.f1pcap."


def test_a_file_that_is_no_recording_is_reported(tmp_path):
    path = tmp_path / "other.f1pcap"
    path.write_bytes(b"not a recording at all")

    code, lines = run(path)

    assert code == 1 and lines[-1] == "other.f1pcap is not a Kalmetra recording."


def test_a_recording_in_progress_is_never_opened(tmp_path):
    # On Windows a reader would keep the recorder from giving the file its final name.
    writer = F1pcapRecordingSink(tmp_path).open(RecordingKey("another_game", 1, "1"), 1_765_000_000.0)
    writer.write(1_765_000_000.0, b"a")
    [partial] = tmp_path.glob("*.part")

    code, lines = run(partial)
    writer.close()

    assert code == 1
    assert len(lines) == 1 and "kalmetra recover" in lines[0]


def test_a_recording_cut_short_sends_what_it_has_and_says_so(tmp_path):
    noise = [random.Random(i).randbytes(1000) for i in range(60)]
    path = saved(tmp_path, noise)
    path.write_bytes(path.read_bytes()[:40_000])

    with consumer() as receiver:
        code, lines = run(path, receiver.getsockname())

        assert [receiver.recv(4096) for _ in range(20)] == noise[:20]
    assert code == 1
    assert re.fullmatch(r".+ is damaged or incomplete\. Packets sent before the damage: \d+\.", lines[-1])


def test_a_seek_past_the_damage_tells_that_nothing_was_sent(tmp_path):
    path = saved(tmp_path, [random.Random(i).randbytes(1000) for i in range(60)])
    path.write_bytes(path.read_bytes()[:40_000])

    code, lines = run(path, plan=ReplayPlan(seek=0.95))

    assert code == 1 and lines[-1].endswith("Packets sent before the damage: 0.")


def test_ctrl_c_while_looking_for_a_target_ends_well(tmp_path, monkeypatch):
    def interrupted(*args) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(socket, "getaddrinfo", interrupted)

    assert run(saved(tmp_path), ("overlay", 20777)) == (0, [])


@pytest.mark.parametrize("seek, shown", [(0.66, "0.66"), (60.0, "60.0"), (1234567.8, "1234567.8")])
def test_a_seek_beyond_the_end_is_reported_with_the_duration(tmp_path, seek, shown):
    code, lines = run(saved(tmp_path), plan=ReplayPlan(seek=seek))

    assert code == 1
    assert lines[-1] == f"There is nothing to send from {shown} s on: the recording lasts 0.65 s."


def test_the_duration_shown_is_never_longer_than_the_recording():
    lines: list[str] = []

    ConsoleReporter(load_translator("en"), lines.append).replay_seek_beyond_end(0.65, 0.6479)

    assert lines == ["There is nothing to send from 0.65 s on: the recording lasts 0.64 s."]


def test_an_unknown_host_is_reported(tmp_path):
    code, lines = run(saved(tmp_path), ("a..b", 20777))

    assert code == 1 and len(lines) == 1 and "a..b" in lines[0]


def test_packets_that_could_not_be_sent_are_reported_and_fail_the_command(tmp_path):
    with consumer() as receiver:
        code, lines = run(saved(tmp_path, [b"x" * 70_000, b"fits"]), receiver.getsockname())

    assert code == 1
    assert lines[-2].startswith("Replay finished. Packets sent: 1. ")
    assert lines[-1].startswith("1 packets could not be sent to 127.0.0.1:")


def test_a_wait_the_system_cannot_take_is_reported(tmp_path):
    code, lines = run(saved(tmp_path), plan=ReplayPlan(rate=1e-12, max_pause=1e12))

    assert code == 1 and lines[-1].startswith("Could not replay")


def test_sending_outside_this_computer_warns_about_the_names_of_other_drivers(tmp_path):
    _, outside = run(saved(tmp_path, [b"a"]), ("192.0.2.7", 20777), run_engine=lambda *args: None)
    _, inside = run(saved(tmp_path, [b"a"]), run_engine=lambda *args: None)

    assert any("names of other drivers" in line and "192.0.2.7:20777" in line for line in outside)
    assert not any("names of other drivers" in line for line in inside)


@pytest.mark.parametrize("loop", [True, False])
def test_ctrl_c_ends_well_with_a_summary(tmp_path, loop):
    def interrupted_while_waiting(packets, sender, plan, progress) -> None:
        def sleep(seconds: float) -> None:
            raise KeyboardInterrupt

        run_replay(packets, sender, plan, progress, clock=lambda: 0.0, sleep=sleep)

    recording = saved(tmp_path, [b"x" * 70_000, b"fits"])  # a packet that failed does not change how Ctrl+C ends
    code, lines = run(recording, plan=ReplayPlan(loop=loop), run_engine=interrupted_while_waiting)

    assert code == 0
    assert any(line.startswith("Replay stopped. Packets sent: 0. Complete cycles: 0. Time: ") for line in lines)
    recording.unlink()  # on Windows this fails if the file was left open
