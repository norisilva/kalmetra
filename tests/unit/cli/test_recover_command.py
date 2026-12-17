import subprocess
import sys
from pathlib import Path

from kalmetra.adapters.inbound.cli.arguments import RecordOptions, RecoverOptions, parse_command
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.adapters.outbound.f1pcap.file_claim import try_claim
from kalmetra.adapters.outbound.f1pcap.recording_files import F1pcapRecordingSink
from kalmetra.domain.recording import RecordingKey
from kalmetra.i18n.translator import load_translator
from kalmetra.main import recover


def make_leftover(directory: Path, packet: bytes = b"p" * 100) -> Path:
    writer = F1pcapRecordingSink(directory).open(RecordingKey("f1_25", 1, "0000000000000001"), 1_765_000_000.0)
    for i in range(200):
        writer.write(1_765_000_000.0 + i, packet)
    finished = Path(writer.close())
    leftover = finished.with_name(finished.name + ".part")
    finished.rename(leftover)
    return leftover


def test_recover_command_takes_the_files_to_recover():
    options = parse_command(["recover", "a.f1pcap.part", "b.f1pcap.part"], load_translator("en"), ["f1_25"])

    assert options.files == [Path("a.f1pcap.part"), Path("b.f1pcap.part")]


def test_record_command_still_parses_its_options(tmp_path):
    options = parse_command(["record", "--data-dir", str(tmp_path)], load_translator("en"), ["f1_25"])

    assert isinstance(options, RecordOptions) and options.data_directory == tmp_path


def test_recover_rewrites_only_the_given_files_and_reports_them(tmp_path):
    leftover = make_leftover(tmp_path)
    untouched = make_leftover(tmp_path / "other")
    lines: list[str] = []
    lowered: list[bool] = []

    exit_code = recover(RecoverOptions([leftover], tmp_path), ConsoleReporter(load_translator("en"), lines.append),
                        lower_priority=lambda: lowered.append(True))

    assert exit_code == 0 and lowered == [True]
    assert [p.name for p in tmp_path.glob("*_interrupted.f1pcap")] == [lines[0].split(": ")[1].rstrip(".")]
    assert untouched.exists()


def run_recover(files: list[Path], lower_priority=lambda: None) -> tuple[int, list[str]]:
    lines: list[str] = []
    options = RecoverOptions(files, files[-1].parent)
    exit_code = recover(options, ConsoleReporter(load_translator("en"), lines.append), lower_priority)
    return exit_code, lines


def test_a_recording_in_use_is_skipped_and_kept(tmp_path):
    leftover = make_leftover(tmp_path)
    owner = try_claim(leftover)

    exit_code, lines = run_recover([leftover])

    owner.release()
    assert exit_code == 0 and lines[0].startswith("Skipped")
    assert leftover.exists()


def test_a_recording_that_cannot_be_read_fails_the_command_and_the_rest_still_runs(tmp_path):
    unreadable = tmp_path / "broken.f1pcap.part"
    unreadable.write_bytes(b"not a recording" * 10)
    leftover = make_leftover(tmp_path / "good")

    exit_code, lines = run_recover([unreadable, leftover])

    assert exit_code == 1
    assert lines[0].startswith("Could not recover broken.f1pcap.part")
    assert lines[1].startswith("Recovered")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["broken.f1pcap.part", "good"]


def test_ctrl_c_stops_recovery_quietly(tmp_path):
    def interrupted() -> None:
        raise KeyboardInterrupt

    exit_code, lines = run_recover([make_leftover(tmp_path)], lower_priority=interrupted)

    assert exit_code == 130 and lines == []


def test_kalmetra_runs_as_a_module_to_recover(tmp_path):
    leftover = make_leftover(tmp_path)

    finished = subprocess.run([sys.executable, "-m", "kalmetra", "--lang", "en", "recover",
                               "--data-dir", str(tmp_path), str(leftover)],
                              capture_output=True, text=True, timeout=60)

    assert finished.returncode == 0 and finished.stdout.startswith("Recovered")
    assert not leftover.exists()


def test_recovery_still_runs_when_the_priority_cannot_be_lowered(tmp_path):
    def refused() -> None:
        raise OSError("access denied")

    exit_code, lines = run_recover([make_leftover(tmp_path)], lower_priority=refused)

    assert exit_code == 0 and lines[0].startswith("Recovered")


def test_a_recovered_session_is_named_after_what_it_was(tmp_path):
    from tests.games.f1_25.packets_2026 import session_packet

    leftover = make_leftover(tmp_path, session_packet(session_type=15, track=29))

    exit_code, lines = run_recover([leftover])

    assert exit_code == 0
    assert [p.name.split("_", 2)[2] for p in tmp_path.glob("*.f1pcap")] == [
        "f1_25_race_jeddah_0000000000000001_interrupted.f1pcap"
    ]


def test_recovery_ends_by_bringing_the_history_up_to_date(tmp_path):
    from tests.games.f1_25.packets_2026 import session_packet

    leftover = make_leftover(tmp_path, session_packet(session_type=15, track=29))

    exit_code, lines = run_recover([leftover])

    assert exit_code == 0
    assert lines[-1].startswith("History updated with ")
    assert lines[-1].endswith("_f1_25_race_jeddah_0000000000000001_interrupted.f1pcap.")
    assert (tmp_path / "kalmetra.db").exists()


def test_a_file_that_does_not_exist_is_reported_and_fails_the_command(tmp_path):
    leftover = make_leftover(tmp_path)

    exit_code, lines = run_recover([tmp_path / "missing.f1pcap.part", leftover])

    assert exit_code == 1
    assert lines[0] == "There is no file missing.f1pcap.part."
    assert lines[1].startswith("Recovered")
