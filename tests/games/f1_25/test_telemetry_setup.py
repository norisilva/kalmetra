import os
from pathlib import Path

import pytest

from kalmetra.domain.settings import GameSetupFailed, GameSetupOutcome
from kalmetra.games.f1_25.telemetry_setup import F125TelemetrySetup

# As the game writes it (EA's UDP specification, "Can I configure the UDP output using an XML File?").
GAME_FILE = (
    '<?xml version="1.0" encoding="UTF-8" ?>\r\n'
    '<hardware_settings_config version="78">\r\n'
    "\t<motion>\r\n"
    '\t\t<dbox enabled="false" />\r\n'
    '\t\t<udp enabled="false" broadcast="true" ip="192.168.0.20" port="20777" sendRate="20" format="2025" '
    'yourTelemetry="restricted" onlineNames="off" />\r\n'
    '\t\t<custom_udp_action_codes enabled="false" />\r\n'
    "\t</motion>\r\n"
    "</hardware_settings_config>\r\n"
)
SET_FOR_20778 = GAME_FILE.replace(
    'enabled="false" broadcast="true" ip="192.168.0.20" port="20777" sendRate="20" format="2025"',
    'enabled="true" broadcast="false" ip="127.0.0.1" port="20778" sendRate="60" format="2026"')


def game_file(tmp_path: Path, content: str = GAME_FILE) -> Path:
    path = tmp_path / "hardware_settings_config.xml"
    path.write_bytes(content.encode("utf-8"))
    return path


def setup(path: Path, running: bool = False) -> F125TelemetrySetup:
    return F125TelemetrySetup(path, game_running=lambda: running)


def test_only_the_telemetry_line_is_changed_and_the_rest_of_the_file_is_kept_byte_for_byte(tmp_path):
    path = game_file(tmp_path)

    assert setup(path).configure(20778) is GameSetupOutcome.CHANGED
    assert path.read_bytes() == SET_FOR_20778.encode("utf-8")


def test_the_original_is_copied_once_before_the_first_change(tmp_path):
    path = game_file(tmp_path)
    game = setup(path)

    game.configure(20778)
    game.configure(20779)

    assert game.backup_file.read_bytes() == GAME_FILE.encode("utf-8")


def test_settings_already_right_are_left_alone(tmp_path):
    path = game_file(tmp_path, SET_FOR_20778)
    game = setup(path)

    assert game.configure(20778) is GameSetupOutcome.ALREADY_SET
    assert not game.backup_file.exists()


def test_with_the_game_open_the_file_is_not_touched(tmp_path):
    # The game writes its settings back on exit, which would undo the change.
    path = game_file(tmp_path)

    assert setup(path, running=True).configure(20778) is GameSetupOutcome.GAME_RUNNING
    assert path.read_bytes() == GAME_FILE.encode("utf-8")


def test_a_game_never_started_on_this_computer_has_no_file_to_set(tmp_path):
    assert setup(tmp_path / "missing.xml").configure(20777) is GameSetupOutcome.NOT_FOUND


@pytest.mark.parametrize("content", [
    GAME_FILE.replace("udp enabled", "nothing enabled").encode("utf-8"),
    GAME_FILE.replace("</motion>", '<udp enabled="false" /></motion>').encode("utf-8"),
    GAME_FILE.encode("utf-16"),
])
def test_a_file_not_as_expected_is_reported_and_left_alone(tmp_path, content):
    path = tmp_path / "hardware_settings_config.xml"
    path.write_bytes(content)
    game = setup(path)

    assert game.configure(20777) is GameSetupOutcome.UNEXPECTED_FILE
    assert path.read_bytes() == content and not game.backup_file.exists()


def test_a_missing_telemetry_setting_is_added_to_the_line(tmp_path):
    path = game_file(tmp_path, GAME_FILE.replace(' sendRate="20"', ""))

    setup(path).configure(20778)

    assert 'port="20778" format="2026" yourTelemetry="restricted" onlineNames="off" sendRate="60" />' in \
        path.read_text(encoding="utf-8")


def test_a_file_starting_with_a_byte_order_mark_keeps_it(tmp_path):
    path = game_file(tmp_path, "\ufeff" + GAME_FILE)

    setup(path).configure(20778)

    assert path.read_bytes() == ("\ufeff" + SET_FOR_20778).encode("utf-8")


def test_a_half_written_copy_left_by_an_earlier_crash_does_not_count_as_the_copy(tmp_path):
    path = game_file(tmp_path)
    game = setup(path)
    game.backup_file.with_name(game.backup_file.name + ".kalmetra-tmp").write_bytes(b"<?xml ver")

    game.configure(20778)

    assert game.backup_file.read_bytes() == GAME_FILE.encode("utf-8")


def test_a_write_that_fails_leaves_the_game_file_and_its_copy_whole_and_no_draft_behind(tmp_path, monkeypatch):
    path = game_file(tmp_path)
    game = setup(path)
    real_replace = os.replace

    def refuse_game_file(source, target):
        if Path(target) == path:
            raise PermissionError("in use")
        real_replace(source, target)

    monkeypatch.setattr("kalmetra.games.f1_25.telemetry_setup.os.replace", refuse_game_file)

    with pytest.raises(GameSetupFailed):
        game.configure(20778)
    assert path.read_bytes() == GAME_FILE.encode("utf-8")
    assert game.backup_file.read_bytes() == GAME_FILE.encode("utf-8")
    assert sorted(file.name for file in tmp_path.iterdir()) == [path.name, game.backup_file.name]


def test_the_game_keeps_its_settings_in_the_documents_folder(tmp_path):
    game = F125TelemetrySetup.in_documents(tmp_path, game_running=lambda: False)

    assert game.settings_file == tmp_path / "My Games" / "F1 25" / "hardwaresettings" / "hardware_settings_config.xml"
