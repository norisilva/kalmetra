from dataclasses import dataclass
from enum import Enum

DEFAULT_TELEMETRY_PORT = 20777


class InvalidSettings(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _is_port(value: object) -> bool:
    return type(value) is int and 1 <= value <= 65535


@dataclass(frozen=True)
class Settings:
    telemetry_port: int = DEFAULT_TELEMETRY_PORT
    forward_port: int | None = None
    configure_game: bool = False

    def __post_init__(self) -> None:
        if not _is_port(self.telemetry_port) or not (self.forward_port is None or _is_port(self.forward_port)):
            raise InvalidSettings("invalid-port")
        if self.forward_port == self.telemetry_port:
            raise InvalidSettings("same-port")
        if type(self.configure_game) is not bool:
            raise InvalidSettings("invalid-choice")


@dataclass(frozen=True)
class GameProfile:
    """What the settings screen needs to know about the game Kalmetra records."""

    id: str
    default_port: int
    can_configure: bool


class GameSetupOutcome(Enum):
    CHANGED = "changed"
    ALREADY_SET = "already-set"
    GAME_RUNNING = "game-running"
    NOT_FOUND = "not-found"
    UNEXPECTED_FILE = "unexpected-file"


class GameSetupFailed(Exception):
    pass
