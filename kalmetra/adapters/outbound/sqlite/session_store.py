import sqlite3
from collections.abc import Sequence
from contextlib import closing
from itertools import chain
from pathlib import Path

from kalmetra.adapters import iso_time
from kalmetra.domain.history import IndexedSession

# Each entry upgrades the schema by one version; never edit one that was released, append a new one.
_MIGRATIONS = (
    (
        """CREATE TABLE recordings (
            id INTEGER PRIMARY KEY,
            path TEXT NOT NULL UNIQUE,
            stamp TEXT NOT NULL,
            indexed_at TEXT NOT NULL
        )""",
        """CREATE TABLE sessions (
            id INTEGER PRIMARY KEY,
            recording_id INTEGER NOT NULL REFERENCES recordings(id) ON DELETE CASCADE,
            game TEXT NOT NULL,
            session_label TEXT NOT NULL,
            part INTEGER NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT NOT NULL,
            packet_count INTEGER NOT NULL,
            finished INTEGER NOT NULL,
            category TEXT,
            session_type TEXT,
            track TEXT,
            online INTEGER,
            UNIQUE (recording_id, session_label)
        )""",
        "CREATE INDEX sessions_by_start ON sessions (started_at)",
        "CREATE INDEX sessions_by_label ON sessions (game, session_label, part)",
        """CREATE TABLE session_extras (
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            value TEXT NOT NULL,
            PRIMARY KEY (session_id, name)
        )""",
        """CREATE TABLE cars (
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            car_index INTEGER NOT NULL,
            is_player INTEGER NOT NULL,
            is_ai INTEGER NOT NULL,
            driver_name TEXT,
            team TEXT,
            final_position INTEGER,
            grid_position INTEGER,
            laps_completed INTEGER,
            best_lap_ms INTEGER,
            total_time_ms INTEGER,
            penalty_ms INTEGER,
            result TEXT,
            PRIMARY KEY (session_id, car_index)
        )""",
        """CREATE TABLE laps (
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            car_index INTEGER NOT NULL,
            lap_number INTEGER NOT NULL,
            lap_time_ms INTEGER NOT NULL,
            sector1_ms INTEGER,
            sector2_ms INTEGER,
            sector3_ms INTEGER,
            valid INTEGER NOT NULL,
            top_speed_kmh INTEGER,
            PRIMARY KEY (session_id, car_index, lap_number)
        )""",
    ),
    (
        "UPDATE cars SET best_lap_ms = NULL WHERE best_lap_ms = 0",
        "UPDATE cars SET total_time_ms = NULL WHERE result IS NOT 'finished'",
    ),
)
SCHEMA_VERSION = len(_MIGRATIONS)
DATABASE_FILE_NAME = "kalmetra.db"
_SECTORS = 3


class NewerSchema(Exception):
    """The database was written by a newer Kalmetra; this one must not touch it."""

    def __init__(self, version: int) -> None:
        super().__init__(f"history schema {version} is newer than {SCHEMA_VERSION}")
        self.version = version


def upgrade_history(database: Path) -> None:
    """Brings an older history to the current schema; a current one is only read, so no write lock is waited for."""
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as reader:
        version = reader.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise NewerSchema(version)
    if version < SCHEMA_VERSION:
        SqliteSessionStore(database, database.parent).close()


def _sectors(times: tuple[int, ...]) -> tuple[int | None, ...]:
    if len(times) > _SECTORS:
        raise ValueError(f"the history keeps at most {_SECTORS} sector times, got {len(times)}")
    return times + (None,) * (_SECTORS - len(times))


class SqliteSessionStore:
    """The session history in one SQLite file next to the recordings; paths are kept relative to that folder."""

    def __init__(self, database: Path, recordings_directory: Path) -> None:
        self._recordings_directory = recordings_directory
        self._connection = sqlite3.connect(database, timeout=30.0, isolation_level=None)
        try:
            self._connection.execute("PRAGMA journal_mode = WAL")  # readers never wait for the indexer
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._migrate()
        except BaseException:
            self._connection.close()
            raise

    def __enter__(self) -> "SqliteSessionStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._connection.close()

    def is_indexed(self, location: str, stamp: str) -> bool:
        row = self._connection.execute("SELECT stamp FROM recordings WHERE path = ?", (self._path(location),)).fetchone()
        return row is not None and row[0] == stamp

    def replace(self, location: str, stamp: str, sessions: Sequence[IndexedSession]) -> None:
        db = self._connection
        db.execute("BEGIN IMMEDIATE")
        try:
            path = self._path(location)
            db.execute("DELETE FROM recordings WHERE path = ?", (path,))
            recording_id = db.execute(
                "INSERT INTO recordings (path, stamp, indexed_at) VALUES (?, ?, ?)",
                (path, stamp, iso_time.now()),
            ).lastrowid
            for session in sessions:
                self._insert_session(recording_id, session)
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise

    def _insert_session(self, recording_id: int, session: IndexedSession) -> None:
        db, details, summary = self._connection, session.details, session.summary
        session_id = db.execute(
            "INSERT INTO sessions (recording_id, game, session_label, part, started_at, ended_at, packet_count,"
            " finished, category, session_type, track, online) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                recording_id, session.game_id, session.session_label, session.part,
                iso_time.from_seconds(session.started_at), iso_time.from_seconds(session.ended_at),
                session.packet_count, summary.finished,
                details.category.value if details else None, details.session_type if details else None,
                details.track if details else None, details.online if details else None,
            ),
        ).lastrowid
        extras = dict(details.extras if details else ()) | dict(summary.extras)
        db.executemany("INSERT INTO session_extras (session_id, name, value) VALUES (?, ?, ?)",
                       [(session_id, name, value) for name, value in extras.items()])
        db.executemany(
            "INSERT INTO cars (session_id, car_index, is_player, is_ai, driver_name, team, final_position,"
            " grid_position, laps_completed, best_lap_ms, total_time_ms, penalty_ms, result)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(session_id, car.car_index, car.is_player, car.is_ai, car.driver_name, car.team, car.final_position,
              car.grid_position, car.laps_completed, car.best_lap_ms, car.total_time_ms, car.penalty_ms, car.result)
             for car in summary.cars],
        )
        db.executemany(
            "INSERT INTO laps (session_id, car_index, lap_number, lap_time_ms, sector1_ms, sector2_ms, sector3_ms,"
            " valid, top_speed_kmh) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(session_id, lap.car_index, lap.lap_number, lap.lap_time_ms, *_sectors(lap.sector_times_ms), lap.valid,
              lap.top_speed_kmh)
             for lap in summary.laps],
        )

    def _path(self, location: str) -> str:
        path = Path(location)
        try:
            return path.resolve().relative_to(self._recordings_directory.resolve()).as_posix()
        except ValueError:
            return path.resolve().as_posix()

    def _migrate(self) -> None:
        db = self._connection
        db.execute("BEGIN IMMEDIATE")  # read the version under the write lock: another process may be migrating
        try:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise NewerSchema(version)
            for statement in chain.from_iterable(_MIGRATIONS[version:]):
                db.execute(statement)
            if version < SCHEMA_VERSION:
                db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
