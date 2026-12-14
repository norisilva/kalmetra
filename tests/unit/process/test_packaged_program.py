import sys
from pathlib import Path

import pytest

from kalmetra.adapters.process import packaged_program
from kalmetra.adapters.process.packaged_program import remove_leftover_unpacks, unpacked_program


def unpack(parent: Path, name: str, program: str = "kalmetra") -> Path:
    folder = parent / name
    (folder / program / "locales").mkdir(parents=True)
    (folder / program / "locales" / "en.json").write_text("{}")
    (folder / "python315.dll").write_bytes(b"x")
    return folder


def test_what_a_killed_run_left_unpacked_is_removed(tmp_path):
    own = unpack(tmp_path, "_MEI1002")
    killed = unpack(tmp_path, "_MEI1001")

    assert remove_leftover_unpacks(own) == [killed]
    assert sorted(path.name for path in tmp_path.iterdir()) == ["_MEI1002"]


def test_other_programs_and_other_folders_are_never_touched(tmp_path):
    own = unpack(tmp_path, "_MEI1002")
    unpack(tmp_path, "_MEI2001", program="other_app")
    unpack(tmp_path, "downloads")
    (tmp_path / "_MEI-notes.txt").write_text("a file")

    assert remove_leftover_unpacks(own) == []
    assert len(list(tmp_path.iterdir())) == 4


@pytest.mark.skipif(sys.platform != "win32", reason="Windows refuses to rename a folder with a file in use")
def test_the_folder_of_a_kalmetra_still_running_is_left_whole(tmp_path):
    own = unpack(tmp_path, "_MEI1002")
    running = unpack(tmp_path, "_MEI1003")

    with open(running / "python315.dll", "rb"):
        assert remove_leftover_unpacks(own) == []

    assert (running / "python315.dll").exists() and (running / "kalmetra" / "locales" / "en.json").exists()


def test_a_removal_cut_short_is_finished_the_next_time(tmp_path):
    own = unpack(tmp_path, "_MEI1002")
    half_removed = unpack(tmp_path, "_MEI1001.kalmetra-leftover")

    assert remove_leftover_unpacks(own) == [half_removed]
    assert not half_removed.exists()


def test_only_the_one_file_program_has_an_unpack_folder(monkeypatch, tmp_path):
    assert unpacked_program() is None

    monkeypatch.setattr(packaged_program.sys, "frozen", True, raising=False)
    monkeypatch.setattr(packaged_program.sys, "_MEIPASS", str(tmp_path), raising=False)
    assert unpacked_program() == tmp_path


def test_only_kalmetra_s_own_helpers_get_the_packaged_program_s_variables():
    from kalmetra.adapters.process.packaged_program import PackagedEnvironment

    environment = {"PATH": "C:\\Windows", "_PYI_ARCHIVE_FILE": "C:\\old\\Kalmetra.exe",
                   "_PYI_APPLICATION_HOME_DIR": "C:\\Temp\\_MEI1", "_PYI_PARENT_PROCESS_LEVEL": "1"}

    packaged = PackagedEnvironment.take_from(environment)

    # A browser started from here must not pass them on: a new Kalmetra.exe opened from it would run the old files.
    assert environment == {"PATH": "C:\\Windows", "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    assert packaged.for_helpers({"PATH": "C:\\Windows", "PYINSTALLER_RESET_ENVIRONMENT": "1"}) == {
        "PATH": "C:\\Windows", "_PYI_ARCHIVE_FILE": "C:\\old\\Kalmetra.exe",
        "_PYI_APPLICATION_HOME_DIR": "C:\\Temp\\_MEI1", "_PYI_PARENT_PROCESS_LEVEL": "1"}


def test_run_from_python_nothing_is_taken():
    from kalmetra.adapters.process.packaged_program import PackagedEnvironment

    environment = {"PATH": "C:\\Windows"}

    assert PackagedEnvironment.take_from(environment).for_helpers(environment) == {"PATH": "C:\\Windows"}
    assert environment == {"PATH": "C:\\Windows"}
