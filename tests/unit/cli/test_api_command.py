import socket
import subprocess
import sys
from pathlib import Path

import pytest

from kalmetra.adapters.inbound.cli.arguments import ApiOptions, parse_command
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.i18n.translator import load_translator
from kalmetra.main import api


def test_api_command_takes_a_port_and_the_data_folder():
    translate = load_translator("en")

    options = parse_command(["api", "--port", "9000", "--data-dir", "here"], translate, ["f1_25"])

    assert options == ApiOptions(9000, Path("here"))
    assert parse_command(["api"], translate, ["f1_25"]).port == 8720


@pytest.mark.parametrize("command", ["api", "record"])
@pytest.mark.parametrize("port", ["0", "70000", "x"])
def test_a_port_outside_the_valid_range_is_refused_in_the_users_language(command, port, capsys):
    with pytest.raises(SystemExit):
        parse_command([command, "--port", port], load_translator("pt-BR"), ["f1_25"])

    assert f"porta inválida: {port}" in capsys.readouterr().err


def test_the_api_listens_only_on_this_computer(tmp_path):
    served: list[tuple] = []
    lines: list[str] = []

    def serve(app, listener: socket.socket) -> None:
        served.append((app, listener.getsockname()))

    exit_code = api(ApiOptions(0, tmp_path), ConsoleReporter(load_translator("en"), lines.append),
                    load_translator("en"), lower_priority=lambda: None, serve=serve)

    assert exit_code == 0
    [(app, (address, port))] = served
    assert address == "127.0.0.1" and app.openapi()["info"]["title"] == "Kalmetra"
    assert lines == [f"History API at http://127.0.0.1:{port}, read only. Press Ctrl+C to stop."]


def test_a_port_in_use_is_reported(tmp_path):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        lines: list[str] = []

        exit_code = api(ApiOptions(port, tmp_path), ConsoleReporter(load_translator("en"), lines.append),
                        load_translator("en"), lower_priority=lambda: None, serve=lambda app, listener: None)

    assert exit_code == 1
    assert lines[0].startswith(f"Could not listen on port {port}")


def test_the_recorder_does_not_load_the_api_libraries():
    # Measured: FastAPI and pydantic add about a second and 28 MiB to a process that never serves.
    loaded = subprocess.run([sys.executable, "-c", "import sys, kalmetra.main; print('fastapi' in sys.modules)"],
                            capture_output=True, text=True, check=True).stdout.strip()

    assert loaded == "False"
