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
