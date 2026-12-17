import socket
from pathlib import Path

import pytest

from kalmetra.adapters.inbound.cli.arguments import RecordOptions, parse_command, requested_language
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.i18n.translator import load_translator
from kalmetra.application.ports import FeedClosed
from kalmetra.adapters.process.background_work import BackgroundWork
from kalmetra.main import GAMES, record


def reporter() -> tuple[ConsoleReporter, list[str]]:
    lines: list[str] = []
    return ConsoleReporter(load_translator("en"), lines.append), lines


def test_port_in_use_is_reported_and_exits_with_failure(tmp_path: Path):
    console, lines = reporter()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as holder:
        holder.bind(("127.0.0.1", 0))
        options = RecordOptions(holder.getsockname()[1], "127.0.0.1", tmp_path, "f1_25")

        assert record(options, console, start_background=lambda arguments: None) == 1

    assert lines[0].startswith("Could not listen on port")


class ClosedFeed:
    port = 20777
    received = dropped = receive_errors = forward_errors = 0

    def __init__(self, port, bind_address, forward_port=None, tap=None):
        pass

    def start(self):
        pass

    def next_packet(self, timeout):
        raise FeedClosed

    def close(self):
        pass


def test_packets_the_other_program_did_not_get_are_told_at_the_end(monkeypatch, tmp_path):
    class OtherProgramClosed(ClosedFeed):
        forward_errors = 3

    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", OtherProgramClosed)
    console, lines = reporter()

    record(RecordOptions(20778, "127.0.0.1", tmp_path, "f1_25", forward_port=20777), console,
           start_background=lambda arguments: FakeProcess([]))

    assert "3 packets could not be passed on to port 20777." in lines


def test_with_every_packet_passed_on_nothing_more_is_told(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    console, lines = reporter()

    record(RecordOptions(20778, "127.0.0.1", tmp_path, "f1_25", forward_port=20777), console,
           start_background=lambda arguments: FakeProcess([]))

    assert not any("could not be passed on" in line for line in lines)


class FakeProcess:
    def __init__(self, events: list[str]):
        self._events = events

    def poll(self):
        return None

    def terminate(self):
        self._events.append("terminated")

    def wait(self, timeout=None):
        self._events.append("waited")


def record_with_closed_feed(monkeypatch, tmp_path: Path) -> list[str]:
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    events: list[str] = []
    console = ConsoleReporter(load_translator("en"), lambda line: events.append(line.split(" ")[0]))

    def start_background(arguments):
        assert arguments[1:3] == ["--data-dir", str(tmp_path)]
        events.append(" ".join([arguments[0], *(Path(a).name for a in arguments[3:])]))
        return FakeProcess(events)

    record(RecordOptions(20777, "127.0.0.1", tmp_path, "f1_25"), console, start_background)
    return events


def test_leftovers_are_recovered_once_listening_and_the_recovery_ends_with_the_recorder(monkeypatch, tmp_path):
    (tmp_path / "a.f1pcap.part").write_bytes(b"")

    events = record_with_closed_feed(monkeypatch, tmp_path)

    assert events == ["Listening", "recover a.f1pcap.part", "terminated", "waited", "Stopped."]


def test_without_leftovers_the_history_is_brought_up_to_date(monkeypatch, tmp_path):
    events = record_with_closed_feed(monkeypatch, tmp_path)

    assert events == ["Listening", "index", "terminated", "waited", "Stopped."]


def test_each_saved_session_is_indexed_in_the_background(tmp_path):
    from kalmetra.domain.recording import EndReason, RecordedSession, RecordingKey
    from kalmetra.main import _IndexAfterSave

    started: list[list[str]] = []
    lines: list[str] = []
    background = BackgroundWork(lambda arguments: started.append(arguments) or FakeProcess([]))
    listener = _IndexAfterSave(ConsoleReporter(load_translator("en"), lines.append), background, tmp_path)

    listener.recording_saved(RecordedSession(RecordingKey("f1_25", 1, "01"), "race.f1pcap", 10, 0.0, 1.0,
                                             EndReason.FINAL_RESULTS))

    assert started == [["index", "--data-dir", str(tmp_path), "race.f1pcap"]]
    assert lines[0].startswith("Saved race.f1pcap")


def test_background_work_stops_for_good_with_the_recorder():
    started: list[list[str]] = []
    background = BackgroundWork(lambda arguments: started.append(arguments) or FakeProcess([]))

    background.stop_all()
    background.run(["index"])

    assert started == []


def test_every_game_option_builds_a_game_module():
    assert all(game.build().game_id == game_id for game_id, game in GAMES.items())


def test_a_crash_in_the_recording_thread_is_handed_back_to_the_caller():
    from kalmetra.main import start_recording_thread

    class ExplodingFeed:
        def next_packet(self, timeout):
            raise OSError("disk full")

    class IdleRecorder:
        def close_all(self):
            pass

    thread, failures = start_recording_thread(ExplodingFeed(), IdleRecorder())
    thread.join(2.0)

    assert [str(error) for error in failures] == ["disk full"]


def test_usage_line_is_translated_once(capsys):
    import pytest

    from kalmetra.adapters.inbound.cli.arguments import parse_command

    with pytest.raises(SystemExit):
        parse_command(["record", "--port", "abc"], load_translator("pt-BR"), ["f1_25"])

    error = capsys.readouterr().err
    assert error.startswith("uso: kalmetra record") and "uso: uso:" not in error


class WaitingFeed(ClosedFeed):
    def __init__(self, port, bind_address, forward_port=None, tap=None):
        self._closed = False

    def next_packet(self, timeout):
        if self._closed:
            raise FeedClosed
        return None

    def close(self):
        self._closed = True


def test_a_stop_request_ends_the_recording_as_ctrl_c_does(monkeypatch, tmp_path):
    import threading

    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", WaitingFeed)
    console, lines = reporter()
    stop = threading.Event()
    stop.set()

    code = record(RecordOptions(20777, "127.0.0.1", tmp_path, "f1_25"), console, lambda arguments: FakeProcess([]),
                  stop)

    assert code == 0
    assert lines[-1].startswith("Stopped.")


@pytest.mark.parametrize("command", ["record", "recover", "index", "api", "update"])
def test_every_command_takes_and_lists_the_language(command, capsys):
    translate = load_translator("en")
    files = ["a.f1pcap"] if command == "recover" else []

    parse_command([command, *files, "--lang", "pt-BR"], translate, ["f1_25"])
    with pytest.raises(SystemExit):
        parse_command([command, "--help"], translate, ["f1_25"])

    assert "--lang" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["--lang", "pt-BR", "record"], ["record", "--lang", "pt-BR"]])
def test_the_language_counts_before_or_after_the_command(argv):
    assert requested_language(argv) == "pt-BR"
