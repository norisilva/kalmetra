import json
import socket
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from kalmetra.adapters.inbound.cli.arguments import (
    START_API_PORT,
    START_DASHBOARD_PORT,
    DEFAULT_BIND_ADDRESS,
    DEFAULT_PORT,
    RecordOptions,
    StartOptions,
    default_data_directory,
    default_settings_file,
    parse_command,
)
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.domain.settings import GameSetupFailed, GameSetupOutcome, Settings
from kalmetra.i18n.translator import load_translator
from kalmetra.main import start
from tests.unit.cli.test_record_command import ClosedFeed, FakeProcess


def test_no_command_opens_the_recorder_with_the_dashboard():
    translate = load_translator("en")

    for argv in ([], ["--lang", "pt-BR"]):
        recording = RecordOptions(DEFAULT_PORT, DEFAULT_BIND_ADDRESS, default_data_directory(), "f1_25")
        assert parse_command(argv, translate, ["f1_25"]) == StartOptions(recording, START_API_PORT,
                                                                       default_settings_file(), START_DASHBOARD_PORT)


def options(directory: Path) -> StartOptions:
    return StartOptions(RecordOptions(DEFAULT_PORT, DEFAULT_BIND_ADDRESS, directory, "f1_25"), 8721,
                        directory / "settings.json")


class Opened:
    def __init__(self, events: list[str]):
        self.events = events

    def __call__(self, url: str) -> None:
        self.events.append(f"open {url}")


def start_with(monkeypatch, tmp_path: Path, feed=ClosedFeed, settings: Settings = Settings(),
               game_setup=None) -> tuple[int, list[str]]:
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", feed)
    events: list[str] = []
    console = ConsoleReporter(load_translator("en"), lambda line: events.append(line.split(" ")[0]))

    def start_background(arguments):
        events.append(arguments[0])
        return FakeProcess(events)

    code = start(options(tmp_path), console, start_background, Opened(events),
                 wait_to_close=lambda: events.append("wait"), settings=settings, game_setup=game_setup)
    return code, events


def test_the_dashboard_starts_first_opens_in_the_browser_and_ends_with_the_recorder(monkeypatch, tmp_path):
    code, events = start_with(monkeypatch, tmp_path)

    assert code == 0
    assert events[:3] == ["api", "dashboard", "History"]
    assert "open http://127.0.0.1:8720/" in events
    assert events[-4:] == ["terminated", "terminated", "waited", "waited"]
    assert "wait" not in events


def test_the_dashboard_is_started_on_its_port_with_the_same_recordings(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    started: list[list[str]] = []
    console = ConsoleReporter(load_translator("en"), lambda line: None)

    start(options(tmp_path), console, lambda arguments: started.append(arguments) or FakeProcess([]),
          lambda url: None, wait_to_close=lambda: None, settings=Settings(), game_setup=None)

    assert started[0] == ["api", "--port", "8721", "--data-dir", str(tmp_path), "--game", "f1_25"]
    assert started[1] == ["dashboard", "--port", "8720", "--api-port", "8721"]


class BusyFeed:
    def __init__(self, port, bind_address, forward_port=None, tap=None):
        raise OSError(10048, "address in use")


def test_when_the_recorder_cannot_start_the_window_stays_open_to_be_read(monkeypatch, tmp_path):
    code, events = start_with(monkeypatch, tmp_path, BusyFeed)

    assert code == 1
    assert events[-6:] == ["terminated", "terminated", "waited", "waited", "Press", "wait"]


class _Info(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"name": "kalmetra"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class kalmetra_dashboard:
    def __init__(self, handler=_Info) -> None:
        self._handler = handler

    def __enter__(self) -> int:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler)
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self._server.server_address[1]

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()


def test_the_browser_opens_once_the_dashboard_answers():
    from kalmetra.adapters.process.browser import open_when_listening

    opened: list[str] = []
    with kalmetra_dashboard() as port:
        assert open_when_listening(port, "http://127.0.0.1/", lambda url: opened.append(url) or True, timeout=2.0)

    assert opened == ["http://127.0.0.1/"]


def test_the_browser_opens_on_a_busy_computer_where_the_first_answers_are_slow():
    from kalmetra.adapters.process.browser import open_when_listening

    class Slow(_Info):
        def do_GET(self):
            time.sleep(1.5)  # the API runs at idle priority
            super().do_GET()

    with kalmetra_dashboard(Slow) as port:
        assert open_when_listening(port, "http://127.0.0.1/", lambda url: True, timeout=8.0)


def test_the_browser_stays_closed_when_the_dashboard_never_answers():
    from kalmetra.adapters.process.browser import open_when_listening

    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        port = unused.getsockname()[1]
    opened: list[str] = []

    assert not open_when_listening(port, "http://127.0.0.1/", opened.append, timeout=0.3)
    assert opened == []


def test_a_browser_that_fails_counts_as_not_opened():
    from kalmetra.adapters.process.browser import open_when_listening

    def broken(url):
        raise ValueError("bad BROWSER setting")

    with kalmetra_dashboard() as port:
        assert not open_when_listening(port, "http://127.0.0.1/", broken, timeout=1.0)
        assert not open_when_listening(port, "http://127.0.0.1/", lambda url: False, timeout=1.0)


class BrokenSink:
    def __init__(self, directory):
        raise PermissionError("recordings folder is read only")


def test_an_unexpected_failure_still_stops_the_dashboard_and_waits_to_be_read(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.F1pcapRecordingSink", BrokenSink)

    code, events = start_with(monkeypatch, tmp_path)

    assert code == 1
    assert events[-7:] == ["terminated", "terminated", "waited", "waited", "Kalmetra", "Press", "wait"]


def test_a_failed_browser_start_is_reported():
    from kalmetra.adapters.process.browser import open_in_background

    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        port = unused.getsockname()[1]
    reported = threading.Event()

    open_in_background(port, "http://127.0.0.1/", lambda url: reported.set(), timeout=0.3)

    assert reported.wait(5.0)


def test_the_browser_does_not_open_another_program_on_the_dashboard_port():
    from kalmetra.adapters.process.browser import open_when_listening

    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        opened: list[str] = []

        assert not open_when_listening(other.getsockname()[1], "http://127.0.0.1/", opened.append, timeout=1.0)

    assert opened == []


class RecordedFeed(ClosedFeed):
    made: list[tuple[int, int | None]] = []

    def __init__(self, port, bind_address, forward_port=None, tap=None):
        RecordedFeed.made.append((port, forward_port))


def test_kalmetra_listens_and_passes_packets_on_as_the_settings_say(monkeypatch, tmp_path):
    RecordedFeed.made = []

    _, events = start_with(monkeypatch, tmp_path, RecordedFeed, Settings(telemetry_port=20778, forward_port=20777))

    assert RecordedFeed.made == [(20778, 20777)]
    assert "Passing" in events


class FakeGame:
    def __init__(self, outcome: GameSetupOutcome = GameSetupOutcome.CHANGED, failure: Exception | None = None):
        self.asked: list[int] = []
        self._outcome = outcome
        self._failure = failure

    def configure(self, port: int) -> GameSetupOutcome:
        self.asked.append(port)
        if self._failure is not None:
            raise self._failure
        return self._outcome


def test_the_game_is_left_alone_unless_the_settings_ask_for_it(monkeypatch, tmp_path):
    made: list[FakeGame] = []

    start_with(monkeypatch, tmp_path, settings=Settings(), game_setup=lambda: made.append(FakeGame()) or made[-1])

    assert made == []


def test_a_failure_getting_ready_to_set_the_game_is_told_and_the_race_is_still_recorded(monkeypatch, tmp_path):
    def no_documents_folder():
        raise OSError("no Documents folder")

    code, events = start_with(monkeypatch, tmp_path, settings=Settings(configure_game=True),
                              game_setup=no_documents_folder)

    assert code == 0
    assert "Could" in events and "Listening" in events


@pytest.mark.parametrize(("game", "said"), [
    (FakeGame(GameSetupOutcome.CHANGED), "Game telemetry set to port 20778."),
    (FakeGame(GameSetupOutcome.ALREADY_SET), "Game telemetry already set to port 20778."),
    (FakeGame(GameSetupOutcome.GAME_RUNNING), "The game is open"),
    (FakeGame(GameSetupOutcome.NOT_FOUND), "The game's settings were not found"),
    (FakeGame(GameSetupOutcome.UNEXPECTED_FILE), "The game's settings file is not as expected"),
    (FakeGame(failure=GameSetupFailed("file is read only")), "Could not set the game's telemetry: file is read only."),
    (FakeGame(failure=RuntimeError("no Documents folder")), "Could not set the game's telemetry: no Documents folder."),
], ids=["changed", "already-set", "game-running", "not-found", "unexpected-file", "failed", "crashed"])
def test_when_asked_the_game_is_set_before_recording_and_the_outcome_told(monkeypatch, tmp_path, game, said):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    lines: list[str] = []
    console = ConsoleReporter(load_translator("en"), lines.append)

    code = start(options(tmp_path), console, lambda arguments: FakeProcess([]), lambda url: None,
                 wait_to_close=lambda: None, settings=Settings(telemetry_port=20778, configure_game=True),
                 game_setup=lambda: game)

    assert code == 0
    assert game.asked == [20778]
    told = next(index for index, line in enumerate(lines) if line.startswith(said))
    assert told < next(index for index, line in enumerate(lines) if line.startswith("Listening"))


def test_the_recorder_cannot_pass_packets_on_to_the_port_it_listens_on(capsys):
    # The packets would come straight back to it, over and over.
    with pytest.raises(SystemExit):
        parse_command(["record", "--port", "20778", "--forward-port", "20778"], load_translator("en"), ["f1_25"])

    assert "cannot be the port Kalmetra listens on" in capsys.readouterr().err


def test_the_recorder_alone_can_pass_packets_on_too():
    options = parse_command(["record", "--forward-port", "20777", "--port", "20778"], load_translator("en"), ["f1_25"])

    assert (options.port, options.forward_port) == (20778, 20777)


def test_the_dashboard_program_is_started_apart_from_the_idle_helpers(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    helpers: list[list[str]] = []
    pages: list[list[str]] = []
    console = ConsoleReporter(load_translator("en"), lambda line: None)

    start(options(tmp_path), console, lambda arguments: helpers.append(arguments) or FakeProcess([]),
          lambda url: None, wait_to_close=lambda: None, settings=Settings(), game_setup=None,
          start_page=lambda arguments: pages.append(arguments) or FakeProcess([]))

    assert [arguments[0] for arguments in helpers] == ["api", "index"]
    assert pages == [["dashboard", "--port", "8720", "--api-port", "8721"]]


def test_the_allowed_addresses_go_to_the_api(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    helpers: list[list[str]] = []

    start(replace(options(tmp_path), allowed_origins=("http://a.example", "http://b.example")),
          ConsoleReporter(load_translator("en"), lambda line: None),
          lambda arguments: helpers.append(arguments) or FakeProcess([]), lambda url: None,
          wait_to_close=lambda: None, settings=Settings(), game_setup=None)

    assert helpers[0][-4:] == ["--allow-origin", "http://a.example", "--allow-origin", "http://b.example"]


def test_without_the_dashboard_program_only_the_api_is_started_and_the_recording_goes_on(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    helpers: list[list[str]] = []
    pages: list[list[str]] = []
    opened: list[str] = []
    lines: list[str] = []

    code = start(options(tmp_path), ConsoleReporter(load_translator("en"), lines.append),
                 lambda arguments: helpers.append(arguments) or FakeProcess([]), opened.append,
                 wait_to_close=lambda: None, settings=Settings(), game_setup=None, dashboard_installed=False,
                 start_page=lambda arguments: pages.append(arguments) or FakeProcess([]))

    assert code == 0 and pages == [] and opened == []
    assert [arguments[0] for arguments in helpers] == ["api", "index"]
    assert any("kalmetra[dashboard]" in line for line in lines)


def test_a_port_for_the_api_that_another_program_holds_still_records_without_the_dashboard(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    started: list[list[str]] = []
    lines: list[str] = []
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        taken = StartOptions(RecordOptions(DEFAULT_PORT, DEFAULT_BIND_ADDRESS, tmp_path, "f1_25"),
                             other.getsockname()[1], tmp_path / "settings.json")
        opened: list[str] = []
        code = start(taken, ConsoleReporter(load_translator("en"), lines.append),
                     lambda arguments: started.append(arguments) or FakeProcess([]), opened.append,
                     wait_to_close=lambda: None, settings=Settings(), game_setup=None)
    assert code == 0 and opened == []
    assert [arguments[0] for arguments in started] == ["index"]
    assert str(taken.api_port) in lines[0] and "recording goes on" in lines[0]


def test_when_the_dashboard_program_cannot_be_started_the_api_does_not_stay_behind(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    events: list[str] = []

    def no_page(arguments):
        raise OSError("blocked")

    code = start(options(tmp_path), ConsoleReporter(load_translator("en"), lambda line: None),
                 lambda arguments: FakeProcess(events), lambda url: None, wait_to_close=lambda: None,
                 settings=Settings(), game_setup=None, start_page=no_page)
    assert code == 1 and events == ["terminated", "waited"]
