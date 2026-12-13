from dataclasses import dataclass
from enum import Enum


class EndReason(Enum):
    FINAL_RESULTS = "final_results"
    SESSION_CHANGED = "session_changed"
    SILENCE = "silence"
    SHUTDOWN = "shutdown"


@dataclass(frozen=True, slots=True)
class SessionTimeouts:
    quiet_after_end: float
    silence: float
    takeover_packets: int


@dataclass(frozen=True, slots=True)
class PacketSession:
    session_id: int
    ends_session: bool = False


@dataclass(frozen=True, slots=True)
class RecordingKey:
    game_id: str
    session_id: int
    session_label: str
    part: int = 1


@dataclass(frozen=True, slots=True)
class RecordedSession:
    key: RecordingKey
    location: str
    packet_count: int
    started_at: float
    ended_at: float
    end_reason: EndReason

    @property
    def duration(self) -> float:
        return self.ended_at - self.started_at
