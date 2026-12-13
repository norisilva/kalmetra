from typing import Protocol

from kalmetra.domain.recording import PacketSession, RecordedSession, RecordingKey, SessionTimeouts


class FeedClosed(Exception):
    pass


class PacketFeed(Protocol):
    def next_packet(self, timeout: float) -> tuple[float, bytes] | None:
        """Next (received_at, packet), None on timeout; raises FeedClosed once closed and drained."""


class GameModule(Protocol):
    @property
    def game_id(self) -> str: ...

    @property
    def session_timeouts(self) -> SessionTimeouts: ...

    def session_of(self, packet: bytes) -> PacketSession | None: ...

    def session_label(self, session_id: int) -> str: ...


class RecordingWriter(Protocol):
    def write(self, received_at: float, packet: bytes) -> None: ...

    def close(self) -> str:
        """Finishes the recording and returns where it was saved."""


class RecordingSink(Protocol):
    def open(self, key: RecordingKey, started_at: float) -> RecordingWriter: ...


class RecordingListener(Protocol):
    def recording_started(self, key: RecordingKey) -> None: ...

    def recording_saved(self, session: RecordedSession) -> None: ...
