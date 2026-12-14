import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from kalmetra.adapters.inbound.cli.arguments import (
    DEFAULT_API_PORT,
    DEFAULT_BIND_ADDRESS,
    DEFAULT_PORT,
    RecordOptions,
    StartOptions,
    default_data_directory,
    parse_command,
)
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.i18n.translator import load_translator
from kalmetra.main import start
from tests.unit.cli.test_record_command import ClosedFeed, FakeProcess


def test_no_command_opens_the_recorder_with_the_dashboard():
    translate = load_translator("en")

    for argv in ([], ["--lang", "pt-BR"]):
        recording = RecordOptions(DEFAULT_PORT, DEFAULT_BIND_ADDRESS, default_data_directory(), "f1_25")
        assert parse_command(argv, translate, ["f1_25"]) == StartOptions(recording, DEFAULT_API_PORT)


def options(directory: Path) -> StartOptions:
    return StartOptions(RecordOptions(DEFAULT_PORT, DEFAULT_BIND_ADDRESS, directory, "f1_25"), 8721)


class Opened:
    def __init__(self, events: list[str]):
        self.events = events

    def __call__(self, url: str) -> None:
        self.events.append(f"open {url}")


def start_with(monkeypatch, tmp_path: Path, feed=ClosedFeed) -> tuple[int, list[str]]:
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", feed)
    events: list[str] = []
    console = ConsoleReporter(load_translator("en"), lambda line: events.append(line.split(" ")[0]))

    def start_background(arguments):
        events.append(arguments[0])
        return FakeProcess(events)

    code = start(options(tmp_path), console, start_background, Opened(events),
                 wait_to_close=lambda: events.append("wait"))
    return code, events


def test_the_dashboard_starts_first_opens_in_the_browser_and_ends_with_the_recorder(monkeypatch, tmp_path):
    code, events = start_with(monkeypatch, tmp_path)

    assert code == 0
    assert events[:2] == ["api", "History"]
    assert "open http://127.0.0.1:8721/" in events
    assert events[-2:] == ["terminated", "waited"]
    assert "wait" not in events


def test_the_dashboard_is_started_on_its_port_with_the_same_recordings(monkeypatch, tmp_path):
    monkeypatch.setattr("kalmetra.main.UdpPacketFeed", ClosedFeed)
    started: list[list[str]] = []
    console = ConsoleReporter(load_translator("en"), lambda line: None)

    start(options(tmp_path), console, lambda arguments: started.append(arguments) or FakeProcess([]),
          lambda url: None, wait_to_close=lambda: None)

    assert started[0] == ["api", "--port", "8721", "--data-dir", str(tmp_path)]


class BusyFeed:
    def __init__(self, port, bind_address):
        raise OSError(10048, "address in use")


def test_when_the_recorder_cannot_start_the_window_stays_open_to_be_read(monkeypatch, tmp_path):
    code, events = start_with(monkeypatch, tmp_path, BusyFeed)

    assert code == 1
    assert events[-4:] == ["terminated", "waited", "Press", "wait"]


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
    def __enter__(self) -> int:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Info)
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
    assert events[-5:] == ["terminated", "waited", "Kalmetra", "Press", "wait"]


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
