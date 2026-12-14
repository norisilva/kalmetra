from pydantic import BaseModel, ConfigDict

from kalmetra.adapters import iso_time

from kalmetra.domain.history import CarSummary, LapSummary, PlayerResult, StoredSession
from kalmetra.domain.settings import GameProfile, Settings
from kalmetra.domain.updates import UpdateCheck

API_VERSION = 1


class Info(BaseModel):
    name: str
    version: str
    api_version: int


class Player(BaseModel):
    car_index: int
    final_position: int | None
    best_lap_ms: int | None
    laps_completed: int

    @classmethod
    def of(cls, result: PlayerResult | None) -> "Player | None":
        if result is None:
            return None
        return cls(car_index=result.car_index, final_position=result.final_position,
                   best_lap_ms=result.best_lap_ms, laps_completed=result.laps_completed)


class Session(BaseModel):
    id: str
    game: str
    session_label: str
    part: int
    started_at: str
    ended_at: str
    packet_count: int
    finished: bool
    category: str | None
    session_type: str | None
    track: str | None
    online: bool | None
    extras: dict[str, str]
    player: Player | None

    @classmethod
    def of(cls, stored: StoredSession) -> "Session":
        return cls(
            id=str(stored.key), game=stored.key.game_id, session_label=stored.key.session_label, part=stored.part,
            started_at=iso_time.from_milliseconds(stored.key.started_at_ms), ended_at=iso_time.from_milliseconds(stored.ended_at_ms),
            packet_count=stored.packet_count, finished=stored.finished, category=stored.category,
            session_type=stored.session_type, track=stored.track, online=stored.online, extras=dict(stored.extras),
            player=Player.of(stored.player),
        )


class SessionList(BaseModel):
    sessions: list[Session]
    total: int
    limit: int
    offset: int


class Car(BaseModel):
    car_index: int
    is_player: bool
    is_ai: bool
    driver_name: str | None
    team: str | None
    final_position: int | None
    grid_position: int | None
    laps_completed: int | None
    best_lap_ms: int | None
    total_time_ms: int | None
    penalty_ms: int | None
    result: str | None

    @classmethod
    def of(cls, car: CarSummary) -> "Car":
        return cls(
            car_index=car.car_index, is_player=car.is_player, is_ai=car.is_ai, driver_name=car.driver_name,
            team=car.team, final_position=car.final_position, grid_position=car.grid_position,
            laps_completed=car.laps_completed, best_lap_ms=car.best_lap_ms, total_time_ms=car.total_time_ms,
            penalty_ms=car.penalty_ms, result=car.result,
        )


class SessionWithCars(Session):
    cars: list[Car]


class Lap(BaseModel):
    car_index: int
    lap_number: int
    lap_time_ms: int
    sector_times_ms: list[int]
    valid: bool
    top_speed_kmh: int | None

    @classmethod
    def of(cls, lap: LapSummary) -> "Lap":
        return cls(car_index=lap.car_index, lap_number=lap.lap_number, lap_time_ms=lap.lap_time_ms,
                   sector_times_ms=list(lap.sector_times_ms), valid=lap.valid, top_speed_kmh=lap.top_speed_kmh)


class LapList(BaseModel):
    laps: list[Lap]


class Languages(BaseModel):
    languages: list[str]
    default: str


class Messages(BaseModel):
    language: str
    messages: dict[str, str]


class Update(BaseModel):
    current_version: str
    latest_version: str | None
    newer: bool
    release_url: str | None
    notes: str | None
    upgrade_command: str | None

    @classmethod
    def of(cls, check: UpdateCheck) -> "Update":
        latest = check.latest
        return cls(current_version=check.current, latest_version=latest and latest.version, newer=check.newer,
                   release_url=latest and latest.page_url, notes=latest and latest.notes,
                   upgrade_command=check.upgrade_command)


class ErrorDetail(BaseModel):
    code: str
    message: str


class Error(BaseModel):
    error: ErrorDetail


class FolderPath(BaseModel):
    path: str


class KalmetraGame(BaseModel):
    id: str
    default_port: int
    can_configure: bool

    @classmethod
    def of(cls, game: GameProfile) -> "KalmetraGame":
        return cls(id=game.id, default_port=game.default_port, can_configure=game.can_configure)


class KalmetraSettings(BaseModel):
    model_config = ConfigDict(strict=True)  # a port sent as text is a mistake, not a port

    telemetry_port: int
    forward_port: int | None
    configure_game: bool

    @classmethod
    def of(cls, settings: Settings) -> "KalmetraSettings":
        return cls(telemetry_port=settings.telemetry_port, forward_port=settings.forward_port,
                   configure_game=settings.configure_game)

    def to_settings(self) -> Settings:
        return Settings(self.telemetry_port, self.forward_port, self.configure_game)
