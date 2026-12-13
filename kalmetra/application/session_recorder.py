import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from kalmetra.application.classification import FailSafeClassifier
from kalmetra.application.ports import GameModule, RecordingListener, RecordingSink, RecordingWriter
from kalmetra.domain.recording import EndReason, RecordedSession, RecordingKey

_log = logging.getLogger(__name__)


@dataclass(slots=True)
class _OpenRecording:
    key: RecordingKey
    writer: RecordingWriter
    classifier: FailSafeClassifier
    started_at: float
    last_packet_at: float
    last_seen: float
    packet_count: int = 0
    end_seen: bool = False


class SessionRecorder:
    """Splits the packet stream into one recording per game session and saves each one when it ends."""

    def __init__(
        self,
        game: GameModule,
        sink: RecordingSink,
        listener: RecordingListener,
        clock: Callable[[], float] = time.monotonic,
        max_open_recordings: int = 4,
    ) -> None:
        self._game = game
        self._sink = sink
        self._listener = listener
        self._clock = clock
        self._timeouts = game.session_timeouts
        self._max_open_recordings = max_open_recordings
        self._open: dict[int, _OpenRecording] = {}
        self._saved_parts: dict[int, int] = {}
        self._latest_session_id: int | None = None
        self.ignored_packets = 0

    def handle(self, received_at: float, packet: bytes) -> None:
        session = self._game.session_of(packet)
        if session is None:
            self.ignored_packets += 1
            return
        recording = self._open.get(session.session_id) or self._start(session.session_id, received_at)
        recording.writer.write(received_at, packet)
        recording.classifier.observe(packet)
        recording.packet_count += 1
        recording.last_packet_at = received_at
        recording.last_seen = self._clock()
        recording.end_seen |= session.ends_session
        self._latest_session_id = session.session_id

    def tick(self) -> None:
        now = self._clock()
        for session_id, recording in list(self._open.items()):
            reason = self._end_reason(session_id, recording, now)
            if reason is not None:
                self._save(session_id, reason)

    def close_all(self) -> None:
        failures = []
        for session_id in list(self._open):
            try:
                self._save(session_id, EndReason.SHUTDOWN)
            except Exception as error:
                failures.append(error)
        if failures:
            raise ExceptionGroup("could not save every open recording", failures)

    def _start(self, session_id: int, received_at: float) -> _OpenRecording:
        if len(self._open) >= self._max_open_recordings:
            self._save(min(self._open, key=lambda sid: self._open[sid].last_seen), EndReason.SESSION_CHANGED)
        part = self._saved_parts.get(session_id, 0) + 1
        key = RecordingKey(self._game.game_id, session_id, self._game.session_label(session_id), part)
        recording = _OpenRecording(
            key,
            self._sink.open(key, received_at),
            FailSafeClassifier(self._game.new_classifier(), key.session_label),
            received_at,
            received_at,
            self._clock(),
        )
        self._open[session_id] = recording
        self._notify(self._listener.recording_started, key)
        return recording

    def _end_reason(self, session_id: int, recording: _OpenRecording, now: float) -> EndReason | None:
        quiet_for = now - recording.last_seen
        if quiet_for >= self._timeouts.quiet_after_end:
            if recording.end_seen:
                return EndReason.FINAL_RESULTS
            if self._taken_over(session_id):
                return EndReason.SESSION_CHANGED
        if quiet_for >= self._timeouts.silence:
            return EndReason.SILENCE
        return None

    def _taken_over(self, session_id: int) -> bool:
        latest = self._open.get(self._latest_session_id)
        return (
            latest is not None
            and self._latest_session_id != session_id
            and latest.packet_count >= self._timeouts.takeover_packets
        )

    def _save(self, session_id: int, reason: EndReason) -> None:
        recording = self._open.pop(session_id)
        self._saved_parts[session_id] = recording.key.part
        details = recording.classifier.details()
        session = RecordedSession(
            key=recording.key,
            location=recording.writer.close(details),
            packet_count=recording.packet_count,
            started_at=recording.started_at,
            ended_at=recording.last_packet_at,
            end_reason=reason,
            details=details,
        )
        self._notify(self._listener.recording_saved, session)

    @staticmethod
    def _notify(callback: Callable, event: object) -> None:
        # A broken listener must never cost the next session its recording.
        try:
            callback(event)
        except Exception:
            _log.exception("recording listener failed")
