from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Protocol

from kalmetra.domain.history import (
    CarSummary,
    IndexedSession,
    LapSummary,
    SessionFilter,
    SessionKey,
    SessionPage,
    SessionSummary,
    StoredSession,
)
from kalmetra.domain.recording import PacketSession, RecordedSession, RecordingKey, SessionDetails, SessionTimeouts
from kalmetra.domain.settings import GameSetupOutcome, Settings
from kalmetra.domain.updates import Release


class FeedClosed(Exception):
    pass


class ReleaseSourceUnavailable(Exception):
    pass


class PacketFeed(Protocol):
    def next_packet(self, timeout: float) -> tuple[float, bytes] | None:
        """Next (received_at, packet), None on timeout; raises FeedClosed once closed and drained."""


class PacketSender(Protocol):
    def send(self, packet: bytes) -> None:
        """Sends the packet as it is; a failure is counted, never raised."""


class SessionClassifier(Protocol):
    def observe(self, packet: bytes) -> None: ...

    def details(self) -> SessionDetails | None:
        """Decided by the majority of what was observed; None if nothing told what the session was."""


class SessionSummarizer(Protocol):
    def observe(self, packet: bytes) -> None: ...

    def summary(self) -> SessionSummary: ...


class GameModule(Protocol):
    @property
    def game_id(self) -> str: ...

    @property
    def session_timeouts(self) -> SessionTimeouts: ...

    def session_of(self, packet: bytes) -> PacketSession | None: ...

    def session_label(self, session_id: int) -> str: ...

    def new_classifier(self) -> SessionClassifier: ...

    def new_summarizer(self) -> SessionSummarizer: ...


class RecordingWriter(Protocol):
    def write(self, received_at: float, packet: bytes) -> None: ...

    def close(self, details: SessionDetails | None) -> str:
        """Finishes the recording and returns where it was saved."""


class RecordingSink(Protocol):
    def open(self, key: RecordingKey, started_at: float) -> RecordingWriter: ...


class RecordingListener(Protocol):
    def recording_started(self, key: RecordingKey) -> None: ...

    def recording_saved(self, session: RecordedSession) -> None: ...


class RecordingSource(Protocol):
    def stamp(self, location: str) -> str:
        """Changes whenever the recording changes."""

    def packets(self, location: str) -> Iterable[tuple[float, bytes]]: ...

    def part(self, location: str) -> int:
        """Which part of its sessions the recording holds, from 1."""


class SessionStore(Protocol):
    def is_indexed(self, location: str, stamp: str) -> bool: ...

    def replace(self, location: str, stamp: str, sessions: Sequence[IndexedSession]) -> None:
        """Swaps everything known about the recording for these sessions, all at once."""


class IndexReporter(Protocol):
    def indexed(self, location: str) -> None: ...

    def index_failed(self, location: str, error: Exception) -> None: ...


class HistoryReader(Protocol):
    def sessions(self, session_filter: SessionFilter, limit: int, offset: int) -> SessionPage:
        """Newest first."""

    def session(self, key: SessionKey) -> StoredSession | None: ...

    def cars(self, key: SessionKey) -> tuple[CarSummary, ...] | None:
        """None when the history has no such session."""

    def laps(self, key: SessionKey, car_index: int | None) -> tuple[LapSummary, ...] | None:
        """By car, then lap; None when the history has no such session."""


class RecordingsFolder(Protocol):
    path: Path

    def open(self) -> None:
        """Shows the folder in the file manager of this computer; raises OSError when it cannot."""


class ReleaseSource(Protocol):
    def latest(self) -> Release | None:
        """None when nothing was released yet; raises ReleaseSourceUnavailable when it cannot be asked."""


class SettingsStore(Protocol):
    def load(self) -> Settings:
        """The saved settings; the defaults when none were saved or the saved ones cannot be read."""

    def save(self, settings: Settings) -> None: ...


class GameTelemetrySetup(Protocol):
    def configure(self, port: int) -> GameSetupOutcome:
        """Makes the game send its telemetry to this computer on the port; raises GameSetupFailed when it cannot."""
