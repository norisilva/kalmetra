import sqlite3
from contextlib import closing
from pathlib import Path

from kalmetra.adapters.inbound.cli.arguments import IndexOptions, parse_command
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.adapters.outbound.f1pcap.recording_files import F1pcapRecordingSink
from kalmetra.domain.recording import RecordingKey, SessionCategory, SessionDetails
from kalmetra.i18n.translator import load_translator
from kalmetra.main import index
from tests.games.f1_25.packets_2026 import (
    SESSION_UID,
    final_classification_packet,
    history_packet,
    participants_packet,
    session_packet,
)

STARTED_AT = 1_765_000_000.0
JEDDAH_RACE = SessionDetails(SessionCategory.RACE, "race", "jeddah", online=False)


def saved_race(directory: Path) -> Path:
    writer = F1pcapRecordingSink(directory).open(RecordingKey("f1_25", SESSION_UID, f"{SESSION_UID:016x}"), STARTED_AT)
    packets = [session_packet(), participants_packet({0: (False, 476, "Owner"), 1: (False, 477, "Someone")}),
               history_packet(0, [(91500, 30100, 31200, 30200, True)]),
               final_classification_packet({0: (1, 1, 2, 3, 91500, 91.5, 0), 1: (2, 1, 1, 3, 92000, 92.0, 0)})]
    for offset, packet in enumerate(packets):
        writer.write(STARTED_AT + offset, packet)
    return Path(writer.close(JEDDAH_RACE))


def run_index(directory: Path, files: list[Path] | None = None) -> tuple[int, list[str]]:
    lines: list[str] = []
    exit_code = index(IndexOptions(files or [], directory), ConsoleReporter(load_translator("en"), lines.append),
                      lower_priority=lambda: None)
    return exit_code, lines


def query(directory: Path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(directory / "kalmetra.db")) as db:
        return db.execute(sql).fetchall()


def test_index_command_takes_files_or_none():
    translate = load_translator("en")

    assert parse_command(["index"], translate, ["f1_25"]).files == []
    assert parse_command(["index", "a.f1pcap"], translate, ["f1_25"]).files == [Path("a.f1pcap")]


def test_every_recording_missing_from_the_history_is_added(tmp_path):
    recording = saved_race(tmp_path)

    exit_code, lines = run_index(tmp_path)

    assert exit_code == 0 and lines == [f"History updated with {recording.name}."]
    assert query(tmp_path, "SELECT session_type, track, finished FROM sessions") == [("race", "jeddah", 1)]
    assert query(tmp_path, "SELECT car_index, is_player, driver_name, final_position FROM cars") == [
        (0, 1, "Owner", 1), (1, 0, None, 2)
    ]
    assert query(tmp_path, "SELECT lap_number, lap_time_ms FROM laps") == [(1, 91500)]


def test_a_recording_already_in_the_history_is_left_as_it_is(tmp_path):
    saved_race(tmp_path)
    run_index(tmp_path)

    assert run_index(tmp_path) == (0, [])


def test_files_of_unknown_games_and_unreadable_files_are_handled(tmp_path):
    (tmp_path / "notes.f1pcap").write_bytes(b"not a recording")
    broken = tmp_path / "2026-12-13_14-05-09_f1_25_bc669339a25c924e.f1pcap"
    broken.write_bytes(b"not a recording either")

    exit_code, lines = run_index(tmp_path)

    assert exit_code == 1
    assert lines == [lines[0]] and lines[0].startswith(f"Could not add {broken.name} to the history")


def test_a_history_from_a_newer_kalmetra_is_reported_in_the_users_language(tmp_path):
    with closing(sqlite3.connect(tmp_path / "kalmetra.db")) as newer:
        newer.execute("PRAGMA user_version = 99")
    lines: list[str] = []

    exit_code = index(IndexOptions([], tmp_path), ConsoleReporter(load_translator("pt-BR"), lines.append),
                      lower_priority=lambda: None)

    assert exit_code == 1
    assert lines == ["O histórico foi gravado por um Kalmetra mais novo. Atualize o Kalmetra para ele continuar em dia."]


def test_ctrl_c_stops_indexing_quietly(tmp_path):
    def interrupted() -> None:
        raise KeyboardInterrupt

    lines: list[str] = []
    exit_code = index(IndexOptions([], tmp_path), ConsoleReporter(load_translator("en"), lines.append), interrupted)

    assert exit_code == 130 and lines == []


def test_a_file_that_does_not_exist_is_reported_and_fails_the_command(tmp_path):
    recording = saved_race(tmp_path)

    exit_code, lines = run_index(tmp_path, [tmp_path / "missing.f1pcap", recording])

    assert exit_code == 1
    assert lines[0] == "There is no file missing.f1pcap."
    assert query(tmp_path, "SELECT count(*) FROM sessions") == [(1,)]


def test_a_folder_given_as_a_file_is_reported_as_missing(tmp_path):
    folder = tmp_path / "folder"
    folder.mkdir()

    exit_code, lines = run_index(tmp_path, [folder])

    assert (exit_code, lines) == (1, ["There is no file folder."])
