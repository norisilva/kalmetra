from dataclasses import dataclass, field
from pathlib import Path

from kalmetra.domain.history import SessionSummary
from kalmetra.domain.recording import (
    PacketSession,
    RecordedSession,
    RecordingKey,
    SessionCategory,
    SessionDetails,
    SessionTimeouts,
)
from kalmetra.domain.updates import Release


def fake_packet(session_id: int, ends_session: bool = False, payload: bytes = b"") -> bytes:
    marker = b"E" if ends_session else b"-"
    return session_id.to_bytes(8, "little") + marker + payload


def fake_key(session_id: int, part: int = 1) -> RecordingKey:
    return RecordingKey("fake", session_id, f"s{session_id}", part)


class FakeClassifier:
    """Describes a session by how many packets it saw, so tests can tell sessions apart."""

    def __init__(self, fails: bool = False, observe_fails: bool = False) -> None:
        self.observed = 0
        self._fails = fails
        self._observe_fails = observe_fails

    def observe(self, packet: bytes) -> None:
        if self._observe_fails:
            raise ValueError("unreadable packet")
        self.observed += 1

    def details(self) -> SessionDetails | None:
        if self._fails:
            raise ValueError("unreadable session packet")
        return SessionDetails(SessionCategory.RACE, "race", "fake_track", online=False,
                              extras=(("packets", str(self.observed)),))


class FakeSummarizer:
    """Summarizes a session by its packet count and whether it saw final results."""

    def __init__(self, fails: bool = False) -> None:
        self.packets = 0
        self.finished = False
        self._fails = fails

    def observe(self, packet: bytes) -> None:
        if self._fails:
            raise RuntimeError("summarizer bug")
        self.packets += 1
        self.finished |= packet[8:9] == b"E"

    def summary(self) -> SessionSummary:
        return SessionSummary(finished=self.finished, extras=(("packets", str(self.packets)),))


class FakeGame:
    game_id = "fake"

    def __init__(self, timeouts: SessionTimeouts = SessionTimeouts(10.0, 120.0, takeover_packets=1),
                 classifier_fails: bool = False, classifier_observe_fails: bool = False,
                 summarizer_fails: bool = False) -> None:
        self.session_timeouts = timeouts
        self._classifier_fails = classifier_fails
        self._classifier_observe_fails = classifier_observe_fails
        self._summarizer_fails = summarizer_fails

    def new_classifier(self) -> FakeClassifier:
        return FakeClassifier(self._classifier_fails, self._classifier_observe_fails)

    def new_summarizer(self) -> FakeSummarizer:
        return FakeSummarizer(self._summarizer_fails)

    def session_of(self, packet: bytes) -> PacketSession | None:
        session_id = int.from_bytes(packet[:8], "little")
        if session_id == 0:
            return None
        return PacketSession(session_id, ends_session=packet[8:9] == b"E")

    def session_label(self, session_id: int) -> str:
        return f"s{session_id}"


class FakeClock:
    def __init__(self, now: float = 0.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@dataclass
class FakeWriter:
    key: RecordingKey
    started_at: float
    packets: list[tuple[float, bytes]] = field(default_factory=list)
    closed: bool = False
    fail_on_close: bool = False
    details: SessionDetails | None = None

    def write(self, received_at: float, packet: bytes) -> None:
        assert not self.closed, "write after close"
        self.packets.append((received_at, packet))

    def close(self, details: SessionDetails | None = None) -> str:
        self.closed = True
        self.details = details
        if self.fail_on_close:
            raise OSError("disk full")
        return f"{self.key.game_id}-{self.key.session_id}-{self.key.part}"


class FakeSink:
    def __init__(self) -> None:
        self.writers: list[FakeWriter] = []
        self.fail_on_close_for: set[int] = set()

    def open(self, key: RecordingKey, started_at: float) -> FakeWriter:
        writer = FakeWriter(key, started_at, fail_on_close=key.session_id in self.fail_on_close_for)
        self.writers.append(writer)
        return writer


class RecordingEvents:
    def __init__(self) -> None:
        self.started: list[RecordingKey] = []
        self.saved: list[RecordedSession] = []

    def recording_started(self, key: RecordingKey) -> None:
        self.started.append(key)

    def recording_saved(self, session: RecordedSession) -> None:
        self.saved.append(session)


class BrokenListener:
    def recording_started(self, key: RecordingKey) -> None:
        raise KeyError("placeholder")

    def recording_saved(self, session: RecordedSession) -> None:
        raise KeyError("placeholder")


class FakeReleases:
    def __init__(self, latest: Release | None = None, failure: Exception | None = None) -> None:
        self._latest = latest
        self._failure = failure
        self.asked = 0

    def latest(self) -> Release | None:
        self.asked += 1
        if self._failure is not None:
            raise self._failure
        return self._latest


class FakeFolder:
    def __init__(self, path: Path = Path("recordings"), failure: OSError | None = None) -> None:
        self.path = path
        self.opened = 0
        self._failure = failure

    def open(self) -> None:
        if self._failure is not None:
            raise self._failure
        self.opened += 1


def fake_game():
    from kalmetra.domain.settings import GameProfile

    return GameProfile("f1_25", default_port=20777, can_configure=True)


class FakeSettings:
    def __init__(self, settings: "Settings | None" = None) -> None:
        from kalmetra.domain.settings import Settings

        self.saved: Settings = settings or Settings()

    def load(self):
        return self.saved

    def save(self, settings) -> None:
        self.saved = settings
