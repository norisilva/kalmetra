from dataclasses import dataclass

from kalmetra.domain.recording import SessionDetails


@dataclass(frozen=True, slots=True)
class CarSummary:
    car_index: int
    is_player: bool
    is_ai: bool
    driver_name: str | None
    team: str | None
    final_position: int | None = None
    grid_position: int | None = None
    laps_completed: int | None = None
    best_lap_ms: int | None = None
    total_time_ms: int | None = None
    penalty_ms: int | None = None
    result: str | None = None

    def __post_init__(self) -> None:
        if self.driver_name is not None and not (self.is_player or self.is_ai):
            raise ValueError("only the player and AI drivers are named; other people stay a car index")


@dataclass(frozen=True, slots=True)
class LapSummary:
    car_index: int
    lap_number: int
    lap_time_ms: int
    sector_times_ms: tuple[int, ...]
    valid: bool
    top_speed_kmh: int | None = None


@dataclass(frozen=True, slots=True)
class SessionSummary:
    finished: bool = False
    cars: tuple[CarSummary, ...] = ()
    laps: tuple[LapSummary, ...] = ()
    extras: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class IndexedSession:
    game_id: str
    session_label: str
    started_at: float
    ended_at: float
    packet_count: int
    details: SessionDetails | None
    summary: SessionSummary
    part: int = 1  # a session that came back after being saved continues in a recording of its own


EARLIEST_MS = -62_135_596_800_000  # 0001-01-01T00:00:00Z, the calendar's first instant
LATEST_MS = 253_402_300_799_999  # 9999-12-31T23:59:59.999Z, its last


@dataclass(frozen=True, slots=True)
class SessionKey:
    """Names a session from outside; database row ids change whenever a recording is read again."""

    game_id: str
    session_label: str
    started_at_ms: int

    def __str__(self) -> str:
        return f"{self.game_id}.{self.session_label}.{self.started_at_ms}"

    @classmethod
    def parse(cls, text: str) -> "SessionKey | None":
        game_id, _, rest = text.partition(".")
        session_label, _, started = rest.rpartition(".")
        if not (game_id and session_label and started.isascii() and started.isdigit()):
            return None
        started_at_ms = int(started)
        if str(started_at_ms) != started or started_at_ms > LATEST_MS:  # one text per key, inside the calendar
            return None
        return cls(game_id, session_label, started_at_ms)


@dataclass(frozen=True, slots=True)
class PlayerResult:
    car_index: int
    final_position: int | None
    best_lap_ms: int | None
    laps_completed: int


@dataclass(frozen=True, slots=True)
class StoredSession:
    key: SessionKey
    part: int
    ended_at_ms: int
    packet_count: int
    finished: bool
    category: str | None
    session_type: str | None
    track: str | None
    online: bool | None
    extras: tuple[tuple[str, str], ...] = ()
    player: PlayerResult | None = None


@dataclass(frozen=True, slots=True)
class SessionFilter:
    game_id: str | None = None
    category: str | None = None
    session_type: str | None = None
    track: str | None = None
    online: bool | None = None
    finished: bool | None = None
    since_ms: int | None = None
    until_ms: int | None = None


@dataclass(frozen=True, slots=True)
class SessionPage:
    sessions: tuple[StoredSession, ...]
    total: int
