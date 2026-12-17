from dataclasses import dataclass, fields
from datetime import datetime
from typing import Any

Json = dict[str, Any]


def _optional_time(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


@dataclass(frozen=True, slots=True)
class Info:
    name: str
    version: str
    api_version: int

    @classmethod
    def from_json(cls, data: Json) -> "Info":
        return cls(data["name"], data["version"], data["api_version"])


@dataclass(frozen=True, slots=True)
class Player:
    car_index: int
    final_position: int | None
    best_lap_ms: int | None
    laps_completed: int

    @classmethod
    def from_json(cls, data: Json | None) -> "Player | None":
        if data is None:
            return None
        return cls(data["car_index"], data["final_position"], data["best_lap_ms"], data["laps_completed"])


@dataclass(frozen=True, slots=True)
class Session:
    id: str
    game: str
    session_label: str
    part: int
    started_at: datetime
    ended_at: datetime
    packet_count: int
    finished: bool
    category: str | None
    session_type: str | None
    track: str | None
    online: bool | None
    extras: dict[str, str]
    player: Player | None

    @classmethod
    def from_json(cls, data: Json) -> "Session":
        return cls(**_session_fields(data))


def _session_fields(data: Json) -> Json:
    return {
        "id": data["id"], "game": data["game"], "session_label": data["session_label"], "part": data["part"],
        "started_at": datetime.fromisoformat(data["started_at"]), "ended_at": datetime.fromisoformat(data["ended_at"]),
        "packet_count": data["packet_count"], "finished": data["finished"], "category": data["category"],
        "session_type": data["session_type"], "track": data["track"], "online": data["online"],
        "extras": dict(data["extras"]), "player": Player.from_json(data["player"]),
    }


@dataclass(frozen=True, slots=True)
class SessionList:
    sessions: list[Session]
    total: int
    limit: int
    offset: int

    @classmethod
    def from_json(cls, data: Json) -> "SessionList":
        return cls([Session.from_json(item) for item in data["sessions"]], data["total"], data["limit"], data["offset"])


@dataclass(frozen=True, slots=True)
class Car:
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
    def from_json(cls, data: Json) -> "Car":
        return cls(
            data["car_index"], data["is_player"], data["is_ai"], data["driver_name"], data["team"],
            data["final_position"], data["grid_position"], data["laps_completed"], data["best_lap_ms"],
            data["total_time_ms"], data["penalty_ms"], data["result"],
        )


@dataclass(frozen=True, slots=True)
class SessionWithCars(Session):
    cars: list[Car]

    @classmethod
    def from_json(cls, data: Json) -> "SessionWithCars":
        return cls(**_session_fields(data), cars=[Car.from_json(item) for item in data["cars"]])


@dataclass(frozen=True, slots=True)
class Lap:
    car_index: int
    lap_number: int
    lap_time_ms: int
    sector_times_ms: tuple[int, ...]
    valid: bool
    top_speed_kmh: int | None

    @classmethod
    def from_json(cls, data: Json) -> "Lap":
        return cls(data["car_index"], data["lap_number"], data["lap_time_ms"], tuple(data["sector_times_ms"]),
                   data["valid"], data["top_speed_kmh"])


@dataclass(frozen=True, slots=True)
class Languages:
    languages: list[str]
    default: str

    @classmethod
    def from_json(cls, data: Json) -> "Languages":
        return cls(list(data["languages"]), data["default"])


@dataclass(frozen=True, slots=True)
class Update:
    current_version: str
    latest_version: str | None
    newer: bool
    release_url: str | None
    notes: str | None
    upgrade_command: str | None

    @classmethod
    def from_json(cls, data: Json) -> "Update":
        return cls(data["current_version"], data["latest_version"], data["newer"], data["release_url"],
                   data["notes"], data["upgrade_command"])


@dataclass(frozen=True, slots=True)
class FolderPath:
    path: str

    @classmethod
    def from_json(cls, data: Json) -> "FolderPath":
        return cls(data["path"])


@dataclass(frozen=True, slots=True)
class KalmetraGame:
    id: str
    default_port: int
    can_configure: bool

    @classmethod
    def from_json(cls, data: Json) -> "KalmetraGame":
        return cls(data["id"], data["default_port"], data["can_configure"])


@dataclass(frozen=True, slots=True)
class KalmetraSettings:
    telemetry_port: int
    forward_port: int | None
    configure_game: bool

    @classmethod
    def from_json(cls, data: Json) -> "KalmetraSettings":
        return cls(data["telemetry_port"], data["forward_port"], data["configure_game"])


@dataclass(frozen=True, slots=True)
class Alert:
    id: int
    alert: str
    priority: int
    side: str
    at: float
    params: dict[str, int]
    text_key: str

    @classmethod
    def from_json(cls, data: Json) -> "Alert":
        return cls(data["id"], data["alert"], data["priority"], data["side"], data["at"], data["params"],
                   data["text_key"])


@dataclass(frozen=True, slots=True)
class AlertBoard:
    """The alerts showing now. `state` is also `lost`, from the kit itself, while the API cannot be reached."""

    schema: str
    state: str
    alerts: tuple[Alert, ...]

    @classmethod
    def from_json(cls, data: Json) -> "AlertBoard":
        return cls(data["schema"], data["state"], tuple(map(Alert.from_json, data["alerts"])))


@dataclass(frozen=True, slots=True)
class SignalStates:
    """What the game shows the driver now. None: not known, as in a pause."""

    flag: str | None
    safety_car: str | None
    in_pit_lane: bool | None
    pit_limiter: bool | None
    pit_speed_margin_kmh: int | None
    pending_penalties: int | None
    track_limit_warnings: int | None
    lap_invalid: bool | None
    overtake_aid: str | None
    car_alongside: str | None
    driving: bool | None

    @classmethod
    def from_json(cls, data: Json) -> "SignalStates":
        return cls(**{field.name: data[field.name] for field in fields(cls)})


@dataclass(frozen=True, slots=True)
class Moment:
    id: int
    moment: str
    at: float
    params: dict[str, int]

    @classmethod
    def from_json(cls, data: Json) -> "Moment":
        return cls(data["id"], data["moment"], data["at"], data["params"])


@dataclass(frozen=True, slots=True)
class Signals:
    """What the game shows the driver, before any rule of the alerts. `state` as in `AlertBoard`."""

    schema: str
    state: str
    signals: SignalStates
    moments: tuple[Moment, ...]

    @classmethod
    def from_json(cls, data: Json) -> "Signals":
        return cls(data["schema"], data["state"], SignalStates.from_json(data["signals"]),
                   tuple(map(Moment.from_json, data["moments"])))


@dataclass(frozen=True, slots=True)
class SoundCounts:
    played: int
    expired: int
    queue_full: int
    muted: int
    no_output: int

    @classmethod
    def from_json(cls, data: Json) -> "SoundCounts":
        return cls(**{field.name: data[field.name] for field in fields(cls)})


@dataclass(frozen=True, slots=True)
class AlertStats:
    state: str
    sound: SoundCounts | None

    @classmethod
    def from_json(cls, data: Json) -> "AlertStats":
        return cls(data["state"], None if data["sound"] is None else SoundCounts.from_json(data["sound"]))
