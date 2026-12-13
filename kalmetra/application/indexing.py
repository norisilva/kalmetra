import logging
from collections.abc import Callable, Iterable

from kalmetra.application.classification import FailSafeClassifier
from kalmetra.application.ports import GameModule, IndexReporter, RecordingSource, SessionStore, SessionSummarizer
from kalmetra.domain.history import IndexedSession, SessionSummary

_log = logging.getLogger(__name__)


class _FailSafeSummarizer:
    """A summarizer that fails leaves the session with an empty summary; the session still enters the history."""

    def __init__(self, summarizer: SessionSummarizer, session_label: str) -> None:
        self._summarizer: SessionSummarizer | None = summarizer
        self._session_label = session_label

    def observe(self, packet: bytes) -> None:
        if self._summarizer is None:
            return
        try:
            self._summarizer.observe(packet)
        except Exception:
            self._give_up()

    def summary(self) -> SessionSummary:
        if self._summarizer is None:
            return SessionSummary()
        try:
            return self._summarizer.summary()
        except Exception:
            self._give_up()
            return SessionSummary()

    def _give_up(self) -> None:
        _log.exception("could not summarize session %s", self._session_label)  # once: summarizing stops here
        self._summarizer = None


class _SessionReading:
    def __init__(self, game: GameModule, session_id: int, first_packet_at: float) -> None:
        self.label = game.session_label(session_id)
        self.classifier = FailSafeClassifier(game.new_classifier(), self.label)
        self.summarizer = _FailSafeSummarizer(game.new_summarizer(), self.label)
        self.started_at = self.ended_at = first_packet_at
        self.packet_count = 0

    def observe(self, received_at: float, packet: bytes) -> None:
        self.classifier.observe(packet)
        self.summarizer.observe(packet)
        self.ended_at = received_at
        self.packet_count += 1

    def result(self, game_id: str, part: int) -> IndexedSession:
        return IndexedSession(game_id, self.label, self.started_at, self.ended_at, self.packet_count,
                              self.classifier.details(), self.summarizer.summary(), part)


def summarize_recording(
    packets: Iterable[tuple[float, bytes]], game: GameModule, part: int = 1
) -> list[IndexedSession]:
    """One summary per game session found in the recording, in the order they started."""
    readings: dict[int, _SessionReading] = {}
    for received_at, packet in packets:
        session = game.session_of(packet)
        if session is None:
            continue
        reading = readings.get(session.session_id)
        if reading is None:
            reading = readings[session.session_id] = _SessionReading(game, session.session_id, received_at)
        reading.observe(received_at, packet)
    return [reading.result(game.game_id, part) for reading in readings.values()]


def index_recording(
    location: str, game: GameModule, source: RecordingSource, store: SessionStore
) -> list[IndexedSession] | None:
    """Puts a recording's sessions in the history; None when the history already has this version of it."""
    stamp = source.stamp(location)
    if store.is_indexed(location, stamp):
        return None
    sessions = summarize_recording(source.packets(location), game, source.part(location))
    store.replace(location, stamp, sessions)
    return sessions


def index_recordings(
    locations: Iterable[str],
    game_of: Callable[[str], GameModule | None],
    source: RecordingSource,
    store: SessionStore,
    reporter: IndexReporter,
) -> bool:
    """Brings the history up to date with these recordings, skipping other games'; False if any could not be read."""
    return all([_index_one(location, game_of, source, store, reporter) for location in locations])


def _index_one(location: str, game_of: Callable[[str], GameModule | None], source: RecordingSource,
               store: SessionStore, reporter: IndexReporter) -> bool:
    game = game_of(location)
    if game is None:
        return True
    try:
        sessions = index_recording(location, game, source, store)
    except Exception as error:
        reporter.index_failed(location, error)
        return False
    if sessions is not None:
        reporter.indexed(location)
    return True
