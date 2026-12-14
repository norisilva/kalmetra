import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from kalmetra.adapters import iso_time
from kalmetra.domain.history import (
    CarSummary,
    LapSummary,
    PlayerResult,
    SessionFilter,
    SessionKey,
    SessionPage,
    StoredSession,
)

_SESSION_COLUMNS = ("s.id, s.game, s.session_label, s.started_at, s.part, s.ended_at, s.packet_count, s.finished,"
                    " s.category, s.session_type, s.track, s.online")
_CAR_COLUMNS = ("car_index, is_player, is_ai, driver_name, team, final_position, grid_position, laps_completed,"
                " best_lap_ms, total_time_ms, penalty_ms, result")
_LAP_COLUMNS = "car_index, lap_number, lap_time_ms, sector1_ms, sector2_ms, sector3_ms, valid, top_speed_kmh"
# The final classification knows best; without it, the player's own lap history.
_PLAYER_RESULT = (
    "SELECT c.session_id, c.car_index, c.final_position,"
    " coalesce(c.best_lap_ms, (SELECT min(l.lap_time_ms) FROM laps l"
    "  WHERE l.session_id = c.session_id AND l.car_index = c.car_index AND l.valid = 1)),"
    " coalesce(c.laps_completed, (SELECT count(*) FROM laps l"
    "  WHERE l.session_id = c.session_id AND l.car_index = c.car_index))"
    " FROM cars c WHERE c.is_player = 1 AND c.session_id IN ({marks})"
)


# A recording renamed or moved is in the history twice: the one read last stands for the session.
_LATEST_READING = (
    "NOT EXISTS (SELECT 1 FROM sessions newer WHERE newer.game = s.game AND newer.session_label = s.session_label"
    " AND newer.started_at = s.started_at AND newer.id > s.id)"
)


def _conditions(session_filter: SessionFilter) -> tuple[str, list[object]]:
    clauses, values = [_LATEST_READING], []
    for column, value in (("game", session_filter.game_id), ("category", session_filter.category),
                          ("session_type", session_filter.session_type), ("track", session_filter.track),
                          ("online", session_filter.online), ("finished", session_filter.finished)):
        if value is not None:
            clauses.append(f"s.{column} = ?")
            values.append(value)
    if session_filter.since_ms is not None:
        clauses.append("s.started_at >= ?")
        values.append(iso_time.from_milliseconds(session_filter.since_ms))
    if session_filter.until_ms is not None:
        clauses.append("s.started_at <= ?")
        values.append(iso_time.from_milliseconds(session_filter.until_ms))
    return " AND ".join(clauses), values


def _optional_bool(value: int | None) -> bool | None:
    return None if value is None else bool(value)


class SqliteHistoryReader:
    """Reads the history without ever writing to it; a missing history reads as an empty one."""

    def __init__(self, database: Path) -> None:
        self._database = database

    def sessions(self, session_filter: SessionFilter, limit: int, offset: int) -> SessionPage:
        where, values = _conditions(session_filter)
        with self._reading() as db:
            if db is None:
                return SessionPage((), 0)
            total = db.execute(f"SELECT count(*) FROM sessions s WHERE {where}", values).fetchone()[0]
            rows = db.execute(
                f"SELECT {_SESSION_COLUMNS} FROM sessions s WHERE {where}"
                " ORDER BY s.started_at DESC, s.id DESC LIMIT ? OFFSET ?",
                [*values, limit, offset],
            ).fetchall()
            return SessionPage(self._stored(db, rows), total)

    def session(self, key: SessionKey) -> StoredSession | None:
        with self._reading() as db:
            row = None if db is None else self._row_of(db, key)
            return None if row is None else self._stored(db, [row])[0]

    def cars(self, key: SessionKey) -> tuple[CarSummary, ...] | None:
        with self._reading() as db:
            row = None if db is None else self._row_of(db, key)
            if row is None:
                return None
            rows = db.execute(f"SELECT {_CAR_COLUMNS} FROM cars WHERE session_id = ? ORDER BY car_index", (row[0],))
            return tuple(
                CarSummary(index, bool(player), bool(ai), *rest) for index, player, ai, *rest in rows.fetchall()
            )

    def laps(self, key: SessionKey, car_index: int | None) -> tuple[LapSummary, ...] | None:
        with self._reading() as db:
            row = None if db is None else self._row_of(db, key)
            if row is None:
                return None
            car_clause, values = ("", [row[0]]) if car_index is None else (" AND car_index = ?", [row[0], car_index])
            rows = db.execute(
                f"SELECT {_LAP_COLUMNS} FROM laps WHERE session_id = ?{car_clause} ORDER BY car_index, lap_number",
                values,
            ).fetchall()
            return tuple(
                LapSummary(car, lap, time, tuple(s for s in (s1, s2, s3) if s is not None), bool(valid), top_speed)
                for car, lap, time, s1, s2, s3, valid, top_speed in rows
            )

    @staticmethod
    def _row_of(db: sqlite3.Connection, key: SessionKey) -> tuple | None:
        return db.execute(
            f"SELECT {_SESSION_COLUMNS} FROM sessions s WHERE s.game = ? AND s.session_label = ? AND s.started_at = ?"
            " ORDER BY s.id DESC LIMIT 1",
            (key.game_id, key.session_label, iso_time.from_milliseconds(key.started_at_ms)),
        ).fetchone()

    @staticmethod
    def _stored(db: sqlite3.Connection, rows: list[tuple]) -> tuple[StoredSession, ...]:
        extras: dict[int, list[tuple[str, str]]] = {row[0]: [] for row in rows}
        players: dict[int, PlayerResult] = {}
        if extras:
            marks = ", ".join("?" * len(extras))
            for session_id, name, value in db.execute(
                f"SELECT session_id, name, value FROM session_extras WHERE session_id IN ({marks}) ORDER BY name",
                list(extras),
            ):
                extras[session_id].append((name, value))
            for session_id, *result in db.execute(_PLAYER_RESULT.format(marks=marks), list(extras)):
                players[session_id] = PlayerResult(*result)
        return tuple(
            StoredSession(
                SessionKey(game, label, iso_time.to_milliseconds(started)), part, iso_time.to_milliseconds(ended),
                packets, bool(finished), category, session_type, track, _optional_bool(online),
                tuple(extras[session_id]), players.get(session_id),
            )
            for session_id, game, label, started, part, ended, packets, finished, category, session_type, track, online
            in rows
        )

    @contextmanager
    def _reading(self) -> Iterator[sqlite3.Connection | None]:
        if not self._database.is_file():
            yield None
            return
        with closing(sqlite3.connect(f"{self._database.resolve().as_uri()}?mode=ro", uri=True)) as db:
            yield db if db.execute("PRAGMA user_version").fetchone()[0] >= 1 else None
