import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from kalmetra.adapters.inbound.cli.arguments import ApiOptions, default_settings_file, parse_command
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.i18n.translator import load_translator
from kalmetra.adapters.outbound.sqlite.session_store import SqliteSessionStore
from kalmetra.main import api
from tests.integration.test_sqlite_session_store import race


def test_api_command_takes_a_port_and_the_data_folder():
    translate = load_translator("en")

    options = parse_command(["api", "--port", "9000", "--data-dir", "here", "--game", "f1_25"], translate, ["f1_25"])

    assert options == ApiOptions(9000, Path("here"), default_settings_file(), "f1_25")
    assert parse_command(["api"], translate, ["f1_25"]).game_id == "f1_25"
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

    exit_code = api(ApiOptions(0, tmp_path, tmp_path / "settings.json", "f1_25"), ConsoleReporter(load_translator("en"), lines.append),
                    load_translator("en"), "en", lower_priority=lambda: None, serve=serve)

    assert exit_code == 0
    [(app, (address, port))] = served
    assert address == "127.0.0.1" and app.openapi()["info"]["title"] == "Kalmetra"
    assert lines == [f"History API at http://127.0.0.1:{port}. Press Ctrl+C to stop."]


def serve_nothing(tmp_path, lines: list[str] | None = None) -> int:
    reporter = ConsoleReporter(load_translator("en"), (lines if lines is not None else []).append)
    return api(ApiOptions(0, tmp_path, tmp_path / "settings.json", "f1_25"), reporter, load_translator("en"), "en", lower_priority=lambda: None,
               serve=lambda app, listener: None)


def test_an_older_history_is_brought_up_to_date_before_it_is_served(tmp_path):
    old = race()
    retired = replace(old.summary.cars[0], best_lap_ms=0, total_time_ms=47654, result="retired")
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as store:
        store.replace(str(tmp_path / "race.f1pcap"), "v1", [replace(old, summary=replace(old.summary, cars=(retired,)))])
    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as database:
        database.execute("PRAGMA user_version = 1")

    assert serve_nothing(tmp_path) == 0

    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as database:
        assert database.execute("SELECT best_lap_ms, total_time_ms FROM cars").fetchall() == [(None, None)]


def test_the_api_creates_no_history_where_there_is_none(tmp_path):
    assert serve_nothing(tmp_path) == 0

    assert not (tmp_path / "kalmetra.db").exists()


def test_a_history_from_a_newer_kalmetra_is_reported_and_still_served(tmp_path):
    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as database:
        database.execute("PRAGMA user_version = 99")
    lines: list[str] = []

    assert serve_nothing(tmp_path, lines) == 0

    assert len(lines) == 2 and lines[1].startswith("History API")


def test_a_current_history_is_served_without_waiting_for_the_indexer(tmp_path):
    SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path).close()
    with closing(sqlite3.connect(tmp_path / "kalmetra.db", isolation_level=None)) as indexer:
        indexer.execute("BEGIN IMMEDIATE")  # the indexer holds the write lock while it saves a session
        started = time.monotonic()

        assert serve_nothing(tmp_path) == 0

        assert time.monotonic() - started < 5


def test_a_history_that_cannot_be_brought_up_to_date_is_reported_as_such(tmp_path, monkeypatch):
    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as database:
        database.execute("PRAGMA user_version = 1")
    monkeypatch.setattr("kalmetra.main.upgrade_history", Mock(side_effect=sqlite3.OperationalError("database is locked")))
    lines: list[str] = []

    assert serve_nothing(tmp_path, lines) == 0

    assert lines[0] == ("Could not bring the history kalmetra.db up to date: database is locked."
                        " The dashboard shows it as it is.")


def test_a_port_in_use_is_reported(tmp_path):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        lines: list[str] = []

        exit_code = api(ApiOptions(port, tmp_path, tmp_path / "settings.json", "f1_25"), ConsoleReporter(load_translator("en"), lines.append),
                        load_translator("en"), "en", lower_priority=lambda: None, serve=lambda app, listener: None)

    assert exit_code == 1
    assert lines[0].startswith(f"Could not listen on port {port}")


def test_the_recorder_does_not_load_the_api_libraries():
    # Measured: FastAPI and pydantic add about a second and 28 MiB to a process that never serves.
    loaded = subprocess.run([sys.executable, "-c", "import sys, kalmetra.main; print('fastapi' in sys.modules)"],
                            capture_output=True, text=True, check=True).stdout.strip()

    assert loaded == "False"


def test_the_api_package_holds_no_page_and_loads_no_dashboard_code():
    import kalmetra

    root = Path(kalmetra.__file__).parent
    assert not [file for file in root.rglob("*") if file.suffix in (".html", ".js", ".css")]
    assert not list(root.rglob("dashboard"))
    code = "import sys, kalmetra.main; print('kalmetra_dashboard' in sys.modules)"
    imported = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert imported == "False"


def test_programs_the_dashboard_opens_do_not_get_the_packaged_programs_variables(tmp_path, monkeypatch):
    # The file manager would pass them on to a Kalmetra.exe opened from it, which would reuse this run's files.
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "C:/Temp/_MEI1234")
    monkeypatch.setenv("PYINSTALLER_RESET_ENVIRONMENT", "0")  # recorded, so the test leaves it as it found it

    serve_nothing(tmp_path)

    assert "_PYI_APPLICATION_HOME_DIR" not in os.environ
    assert os.environ["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
