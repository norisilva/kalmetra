import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing

import pytest

from kalmetra.care.adapters.preferences.sqlite_preferences import SCHEMA_VERSION, SqlitePreferences
from kalmetra.care.application.ports import PreferencesDamaged, PreferencesUnavailable
from kalmetra.care.domain.preferences import CarePreferences

QUIET = CarePreferences(enabled=False, sound=False, volume=30, muted=frozenset({"blue_flag", "yellow_flag"}),
                        car_alongside_repeat=2.5, break_every=90, large_text=True, read_out=False)


def test_what_is_saved_is_read_back_by_another_program(tmp_path):
    SqlitePreferences(tmp_path / "care.db").save(QUIET)
    assert SqlitePreferences(tmp_path / "care.db").load() == QUIET


def test_saving_again_replaces_everything(tmp_path):
    store = SqlitePreferences(tmp_path / "care.db")
    store.save(QUIET)
    store.save(CarePreferences())
    assert store.load() == CarePreferences()


def test_reading_before_anything_was_saved_finds_nothing_and_creates_nothing(tmp_path):
    assert SqlitePreferences(tmp_path / "care.db").load() is None
    assert list(tmp_path.iterdir()) == []


def test_saving_creates_the_folder(tmp_path):
    SqlitePreferences(tmp_path / "new" / "care.db").save(QUIET)
    assert SqlitePreferences(tmp_path / "new" / "care.db").load() == QUIET


def set_version(path, version):
    with closing(sqlite3.connect(path)) as db:
        db.execute(f"PRAGMA user_version = {version}")


def test_a_damaged_file_is_told_apart_and_saving_repairs_it(tmp_path):
    (tmp_path / "care.db").write_bytes(b"not a database" * 100)
    store = SqlitePreferences(tmp_path / "care.db")
    with pytest.raises(PreferencesDamaged):
        store.load()
    store.save(QUIET)
    assert store.load() == QUIET
    assert (tmp_path / "care.db.damaged").read_bytes().startswith(b"not a database")


def test_repairing_waits_for_who_is_reading_the_damaged_file(tmp_path):
    (tmp_path / "care.db").write_bytes(b"not a database" * 100)
    reader = open(tmp_path / "care.db", "rb")  # on Windows it cannot be renamed until it is closed
    closing_soon = threading.Timer(0.1, reader.close)
    closing_soon.start()
    store = SqlitePreferences(tmp_path / "care.db")
    store.save(QUIET)
    closing_soon.join()
    assert store.load() == QUIET


def test_a_database_without_its_tables_is_damaged_too(tmp_path):
    set_version(tmp_path / "care.db", SCHEMA_VERSION)
    store = SqlitePreferences(tmp_path / "care.db")
    with pytest.raises(PreferencesDamaged):
        store.load()
    store.save(QUIET)
    assert store.load() == QUIET


@pytest.mark.parametrize(("name", "value"), [("volume", "900"), ("volume", "loud"), ("enabled", "maybe"),
                                              ("break_every", "5"), ("car_alongside_repeat", "nan")])
def test_a_value_that_makes_no_sense_is_damage_that_saving_repairs(tmp_path, name, value):
    store = SqlitePreferences(tmp_path / "care.db")
    store.save(QUIET)
    with closing(sqlite3.connect(tmp_path / "care.db")) as db, db:
        db.execute("UPDATE preference SET value = ? WHERE name = ?", (value, name))
    with pytest.raises(PreferencesDamaged):
        store.load()
    store.save(QUIET)
    assert store.load() == QUIET


def test_a_file_from_a_newer_kalmetra_is_neither_read_nor_written(tmp_path):
    store = SqlitePreferences(tmp_path / "care.db")
    store.save(QUIET)
    set_version(tmp_path / "care.db", SCHEMA_VERSION + 1)
    before = (tmp_path / "care.db").read_bytes()
    for attempt in (store.load, lambda: store.save(CarePreferences())):
        with pytest.raises(PreferencesUnavailable) as refused:
            attempt()
        assert refused.type is PreferencesUnavailable
    assert (tmp_path / "care.db").read_bytes() == before


def test_a_busy_file_is_unavailable_at_once_for_who_cannot_wait(tmp_path):
    store = SqlitePreferences(tmp_path / "care.db")
    store.save(QUIET)
    with closing(sqlite3.connect(tmp_path / "care.db", isolation_level=None)) as other:
        other.execute("BEGIN EXCLUSIVE")
        started = time.monotonic()
        with pytest.raises(PreferencesUnavailable) as refused:
            store.load(wait=0.0)
        assert refused.type is PreferencesUnavailable
        assert time.monotonic() - started < 0.5
    assert store.load() == QUIET


def test_a_save_cut_by_a_crash_leaves_what_was_there_before(tmp_path):
    store = SqlitePreferences(tmp_path / "care.db")
    store.save(QUIET)
    crash = ("import os, sqlite3, sys\n"
             "db = sqlite3.connect(sys.argv[1], isolation_level=None)\n"
             "db.execute('PRAGMA cache_spill = 1'); db.execute('PRAGMA cache_size = 1')\n"
             "db.execute('BEGIN IMMEDIATE'); db.execute('DELETE FROM preference')\n"
             "db.executemany('INSERT INTO muted_alert VALUES (?)', [(str(i) * 50,) for i in range(5000)])\n"
             "os._exit(1)\n")
    subprocess.run([sys.executable, "-c", crash, str(tmp_path / "care.db")], check=False)
    assert (tmp_path / "care.db-journal").exists()
    assert store.load() == QUIET


def test_only_preferences_are_kept(tmp_path):
    SqlitePreferences(tmp_path / "care.db").save(QUIET)
    with closing(sqlite3.connect(tmp_path / "care.db")) as db:
        assert dict(db.execute("SELECT name, value FROM preference")) == {
            "enabled": "0", "sound": "0", "volume": "30", "car_alongside_repeat": "2.5", "break_every": "90",
            "large_text": "1", "read_out": "0"}
        assert [row[0] for row in db.execute("SELECT alert FROM muted_alert ORDER BY alert")] == ["blue_flag",
                                                                                                 "yellow_flag"]


def test_a_file_from_before_a_preference_existed_keeps_the_others_and_takes_its_default(tmp_path):
    store = SqlitePreferences(tmp_path / "care.db")
    store.save(QUIET)
    with closing(sqlite3.connect(tmp_path / "care.db")) as db, db:
        db.execute("DELETE FROM preference WHERE name NOT IN ('enabled', 'sound', 'volume')")

    assert store.load() == CarePreferences(enabled=False, sound=False, volume=30, muted=QUIET.muted)
