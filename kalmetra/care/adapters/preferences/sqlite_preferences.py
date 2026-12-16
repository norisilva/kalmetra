import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from kalmetra.care.application.ports import PreferencesDamaged, PreferencesUnavailable
from kalmetra.care.domain.preferences import CarePreferences

DATABASE_FILE_NAME = "care.db"
SCHEMA_VERSION = 1
_SCHEMA = """
CREATE TABLE preference (name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE muted_alert (alert TEXT PRIMARY KEY) WITHOUT ROWID;
"""
_SWITCHES = {"0": False, "1": True}
_ADDED_LATER = {"car_alongside_repeat": float, "break_every": int, "large_text": _SWITCHES.__getitem__,
                "read_out": _SWITCHES.__getitem__}  # a file may come from before one of them
# Waiting cures the other errors, such as a busy file. These say that what is there is no file of ours.
_DAMAGE = frozenset({sqlite3.SQLITE_ERROR, sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB})


class SqlitePreferences:
    """Care's own file, written by the dashboard and read by the recorder."""

    def __init__(self, database: Path) -> None:
        self._database = database

    def load(self, wait: float = 2.0) -> CarePreferences | None:
        if not self._database.is_file():
            return None
        # Not read-only: after a crash in the middle of a save, the first to open the file has to undo it.
        location = f"{self._database.resolve().as_uri()}?mode=rw"
        try:
            with closing(sqlite3.connect(location, uri=True, timeout=wait, isolation_level=None)) as db:
                db.execute("BEGIN")  # both tables as one save left them
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    return None
                _refuse_newer(version)
                saved = dict(db.execute("SELECT name, value FROM preference"))
                muted = frozenset(row[0] for row in db.execute("SELECT alert FROM muted_alert"))
            return CarePreferences(_SWITCHES[saved["enabled"]], _SWITCHES[saved["sound"]], int(saved["volume"]), muted,
                                   **{name: read(saved[name]) for name, read in _ADDED_LATER.items()
                                      if name in saved})
        except sqlite3.Error as error:
            raise _meaning(error) from error
        except (KeyError, ValueError) as error:
            raise PreferencesDamaged(str(error)) from error

    def save(self, preferences: CarePreferences) -> None:
        try:
            self._database.parent.mkdir(parents=True, exist_ok=True)
            try:
                self._write(preferences)
            except PreferencesDamaged:
                self._set_damaged_aside()
                self._write(preferences)
        except OSError as error:
            raise PreferencesUnavailable(str(error)) from error

    def _write(self, preferences: CarePreferences) -> None:
        values = {"enabled": str(int(preferences.enabled)), "sound": str(int(preferences.sound)),
                  "volume": str(preferences.volume),
                  "car_alongside_repeat": str(preferences.car_alongside_repeat),
                  "break_every": str(preferences.break_every), "large_text": str(int(preferences.large_text)),
                  "read_out": str(int(preferences.read_out))}
        try:
            with closing(sqlite3.connect(self._database, timeout=2.0, isolation_level=None)) as db:
                db.execute("BEGIN IMMEDIATE")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                _refuse_newer(version)
                if version == 0:
                    for statement in _SCHEMA.strip().splitlines():
                        db.execute(statement)
                    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                db.executemany("INSERT OR REPLACE INTO preference VALUES (?, ?)", values.items())
                db.execute("DELETE FROM muted_alert")
                db.executemany("INSERT INTO muted_alert VALUES (?)", [(alert,) for alert in preferences.muted])
                db.execute("COMMIT")
        except sqlite3.Error as error:
            raise _meaning(error) from error

    def _set_damaged_aside(self) -> None:
        _move(self._database, self._database.with_name(f"{self._database.name}.damaged"))
        # Left behind, SQLite would take it for an unfinished save of the new file.
        self._database.with_name(f"{self._database.name}-journal").unlink(missing_ok=True)


def _move(source: Path, target: Path, tries: int = 20) -> None:
    for _ in range(tries - 1):
        try:
            return os.replace(source, target)
        except PermissionError:  # Windows refuses while the recorder reads the file
            time.sleep(0.02)
    os.replace(source, target)


def _refuse_newer(version: int) -> None:
    if version > SCHEMA_VERSION:
        raise PreferencesUnavailable("written by a newer Kalmetra")


def _meaning(error: sqlite3.Error) -> PreferencesUnavailable:
    code = getattr(error, "sqlite_errorcode", sqlite3.SQLITE_ERROR) & 0xFF  # the rest only details it
    return (PreferencesDamaged if code in _DAMAGE else PreferencesUnavailable)(str(error))
