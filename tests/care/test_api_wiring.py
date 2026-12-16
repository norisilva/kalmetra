"""The API with the live alerts, put together as the program does it."""
import json
import socket
import subprocess
import sys
import time
from http.client import HTTPConnection

from kalmetra import main as program
from kalmetra.adapters.inbound.cli.arguments import ApiOptions
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.care.adapters.live.board_sender import BoardSender
from kalmetra.i18n.translator import load_translator

ENGLISH = load_translator("en", program.LOCALE_PACKAGES)


def served(tmp_path, port: int, serve) -> int:
    settings = tmp_path / "settings.json"
    return program.api(ApiOptions(port, tmp_path, settings, "f1_25"), ConsoleReporter(ENGLISH, lambda line: None),
                       ENGLISH, "en", lower_priority=lambda: None, normal_priority=lambda: None, serve=serve)


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def udp_is_taken(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return True
    return False


def test_the_alerts_come_in_on_the_port_number_of_the_api_and_the_port_is_given_back(tmp_path, capsys):
    taken = []
    port = free_port()
    assert served(tmp_path, port, lambda app, listener: taken.append(udp_is_taken(port))) == 0
    assert taken == [True] and not udp_is_taken(port)
    assert capsys.readouterr().out == ""


def test_it_never_listens_on_the_port_of_the_telemetry(tmp_path, capsys):
    port = free_port()
    (tmp_path / "settings.json").write_text(json.dumps({"telemetry_port": port}), "utf-8")
    taken = []
    assert served(tmp_path, port, lambda app, listener: taken.append(udp_is_taken(port))) == 0
    assert taken == [False]
    assert "cannot show the alerts" in capsys.readouterr().out


def test_a_port_taken_by_another_program_costs_only_the_live_alerts(tmp_path, capsys):
    port = free_port()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
        other.bind(("127.0.0.1", port))
        assert served(tmp_path, port, lambda app, listener: None) == 0
    assert str(port) in capsys.readouterr().out


def test_the_program_itself_passes_the_alerts_on(tmp_path):
    port = free_port()
    environment = {**program.os.environ, "LOCALAPPDATA": str(tmp_path), "XDG_DATA_HOME": str(tmp_path)}
    api = subprocess.Popen([sys.executable, "-m", "kalmetra", "api", "--port", str(port), "--data-dir", str(tmp_path)],
                           env=environment, stdout=subprocess.DEVNULL)
    sender = BoardSender(port)
    try:
        deadline = time.monotonic() + 30
        state = None
        while state != "playing" and time.monotonic() < deadline:
            sender.tick(playing=True, enabled=True)
            state = state_told_by(port)
        assert state == "playing"
    finally:
        sender.close()
        api.terminate()
        api.wait()


def state_told_by(port: int) -> str | None:
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", "/v1/care/alerts")
        return json.loads(connection.getresponse().read())["state"]
    except OSError:
        time.sleep(0.1)
        return None
    finally:
        connection.close()


def test_the_alerts_of_the_recorder_do_not_load_the_api_libraries():
    code = ("import sys, kalmetra.care.adapters.live_alerts; "
            "print({'fastapi', 'pydantic', 'asyncio'} & set(sys.modules))")
    loaded = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert loaded == "set()"
