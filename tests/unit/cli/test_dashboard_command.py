import socket
import sys
import threading

from kalmetra.adapters.inbound.cli.arguments import DashboardOptions, parse_command
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.i18n.translator import load_translator
from kalmetra.main import dashboard


def test_the_dashboard_command_takes_its_port_and_the_one_of_the_api():
    translate = load_translator("en")
    assert parse_command(["dashboard"], translate, ["f1_25"]) == DashboardOptions(8730, 8720)
    assert parse_command(["dashboard", "--port", "8720", "--api-port", "8721"], translate,
                         ["f1_25"]) == DashboardOptions(8720, 8721)


def test_a_port_in_use_is_reported_in_the_language_of_the_driver():
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        lines: list[str] = []
        code = dashboard(DashboardOptions(port, 1), ConsoleReporter(load_translator("pt-BR"), lines.append))
    assert code == 1 and str(port) in lines[0]


def test_without_the_dashboard_program_the_command_says_how_to_get_it(monkeypatch):
    monkeypatch.setitem(sys.modules, "kalmetra_dashboard", None)
    monkeypatch.setitem(sys.modules, "kalmetra_dashboard.server", None)
    lines: list[str] = []

    code = dashboard(DashboardOptions(0, 8721), ConsoleReporter(load_translator("en"), lines.append))

    assert code == 1
    assert lines == ['The dashboard is not installed. To get it: python -m pip install "kalmetra[dashboard]".']


def test_it_serves_until_it_is_stopped(monkeypatch):
    lines: list[str] = []
    stopped = threading.Event()

    def interrupted(self):
        stopped.set()
        raise KeyboardInterrupt

    monkeypatch.setattr("kalmetra_dashboard.server.DashboardServer.serve_forever", interrupted)
    code = dashboard(DashboardOptions(0, 8721), ConsoleReporter(load_translator("en"), lines.append))
    assert code == 0 and stopped.is_set()
    assert lines == ["Dashboard at http://127.0.0.1:0, with the API at port 8721. Press Ctrl+C to stop."]
