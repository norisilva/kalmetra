import math
import unicodedata
from collections.abc import Callable, Sequence
from pathlib import Path

from kalmetra.application.replay import ReplayProgress
from kalmetra.domain.recording import RecordedSession, RecordingKey, SessionDetails
from kalmetra.domain.settings import GameSetupOutcome
from kalmetra.domain.updates import UpdateCheck
from kalmetra.i18n.translator import Translator


_TEXT_DIRECTION = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


def _printable(text: str) -> str:
    # Release notes come from the internet: no control or direction character reaches the terminal to steer it.
    lines = text.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(char for char in lines if char in "\n\t"
                   or (unicodedata.category(char) != "Cc" and char not in _TEXT_DIRECTION))


def format_duration(seconds: float) -> str:
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes}:{secs:02}"


class ConsoleReporter:
    def __init__(self, translate: Translator, emit: Callable[[str], None] = print) -> None:
        self._translate = translate
        self._emit = emit

    def listening(self, port: int, directory: Path) -> None:
        self._say("record.listening", port=port, directory=directory)

    def forwarding(self, port: int) -> None:
        self._say("record.forwarding", port=port)

    def not_forwarded(self, count: int, port: int) -> None:
        self._say("record.not_forwarded", count=self._number(count), port=port)

    def game_setup(self, outcome: GameSetupOutcome, port: int) -> None:
        self._say(f"game_setup.{outcome.value.replace('-', '_')}", port=port)

    def game_setup_failed(self, error: Exception) -> None:
        self._say("game_setup.failed", error=error)

    def api_listening(self, port: int) -> None:
        self._say("api.listening", port=port)

    def dashboard_listening(self, port: int, api_port: int) -> None:
        self._say("dashboard.listening", port=port, api_port=api_port)

    def dashboard_address(self, url: str) -> None:
        self._say("start.dashboard", url=url)

    def started_without_dashboard(self) -> None:
        self._say("start.dashboard_not_installed")

    def dashboard_not_installed(self) -> None:
        self._say("dashboard.not_installed")

    def dashboard_skipped(self, port: int, error: OSError) -> None:
        self._say("start.dashboard_skipped", port=port, error=error.strerror or error)

    def dashboard_unavailable(self, url: str) -> None:
        self._say("start.dashboard_unavailable", url=url)

    def start_failed(self, error: Exception) -> None:
        self._say("start.failed", error=error)

    def press_enter_to_close(self) -> None:
        self._say("start.press_enter")

    def port_unavailable(self, port: int, error: OSError) -> None:
        self._say("record.port_in_use", port=port, error=error.strerror or error)

    def file_missing(self, path: Path) -> None:
        self._say("cli.file_missing", file=path.name)

    def replaying(self, path: Path, targets: Sequence[str]) -> None:
        self._say("replay.started", file=path.name, targets=", ".join(targets))

    def replaying_outside(self, targets: Sequence[str]) -> None:
        self._say("replay.outside", targets=", ".join(targets))

    def replay_finished(self, packets: int, progress: ReplayProgress) -> None:
        self._say("replay.finished", summary=self._replay_summary(packets, progress))

    def replay_stopped(self, packets: int, progress: ReplayProgress) -> None:
        self._say("replay.stopped", summary=self._replay_summary(packets, progress))

    def _replay_summary(self, packets: int, progress: ReplayProgress) -> str:
        summary = self._translate("replay.summary", packets=self._number(packets), cycles=self._number(progress.cycles),
                                  seconds=f"{progress.elapsed:.2f}")
        if progress.largest_drift is None:
            return summary
        return f"{summary} " + self._translate("replay.drift", milliseconds=f"{progress.largest_drift * 1000:.1f}")

    def replay_not_sent(self, count: int, target: str, error: str) -> None:
        self._say("replay.not_sent", count=self._number(count), target=target, error=error)

    def replay_unknown_target(self, host: str, error: Exception) -> None:
        self._say("replay.unknown_target", host=host, error=error)

    def replay_seek_beyond_end(self, seek: float, duration: float) -> None:
        self._say("replay.seek_beyond_end", seek=seek, duration=math.floor(duration * 100) / 100)

    def replay_unfinished(self, path: Path) -> None:
        self._say("replay.unfinished", file=path.name)

    def replay_not_a_recording(self, path: Path) -> None:
        self._say("replay.not_a_recording", file=path.name)

    def replay_empty(self, path: Path) -> None:
        self._say("replay.empty", file=path.name)

    def replay_damaged(self, path: Path, sent: int) -> None:
        self._say("replay.damaged", file=path.name, packets=self._number(sent))

    def replay_failed(self, path: Path, error: Exception) -> None:
        self._say("replay.failed", file=path.name, error=error)

    def recovered(self, path: Path) -> None:
        self._say("record.recovered", file=path.name)

    def recovery_in_use(self, path: Path) -> None:
        self._say("record.recovery_in_use", file=path.name)

    def recovery_failed(self, path: Path, error: Exception) -> None:
        self._say("record.recovery_failed", file=path.name, error=error)

    def indexed(self, location: str) -> None:
        self._say("index.added", file=Path(location).name)

    def index_failed(self, location: str, error: Exception) -> None:
        self._say("index.failed", file=Path(location).name, error=error)

    def history_upgrade_failed(self, location: str, error: Exception) -> None:
        self._say("api.history_upgrade_failed", file=Path(location).name, error=error)

    def history_newer(self) -> None:
        self._say("index.newer_schema")

    def update_available(self, check: UpdateCheck) -> None:
        self._say("update.available", latest=check.latest.version, current=check.current, page=check.latest.page_url)
        notes = _printable(check.latest.notes).strip()
        if notes:
            self._say("update.notes", notes=notes)
        if check.upgrade_command is None:
            self._say("update.download")
        else:
            self._say("update.how", command=check.upgrade_command)

    def update_not_needed(self, current: str) -> None:
        self._say("update.newest", current=current)

    def update_unavailable(self, error: Exception) -> None:
        self._say("update.unavailable", error=error)

    def recording_started(self, key: RecordingKey) -> None:
        self._say("record.session_started", session_id=key.session_label, game=self._translate(f"{key.game_id}.name"))

    def recording_saved(self, session: RecordedSession) -> None:
        facts = dict(
            file=Path(session.location).name,
            packets=self._number(session.packet_count),
            duration=format_duration(session.duration),
            reason=self._translate(f"record.reason.{session.end_reason.value}"),
        )
        if session.details is None:
            self._say("record.session_saved", **facts)
        else:
            description = self._describe(session.key.game_id, session.details)
            self._say("record.session_saved_classified", session=description, **facts)

    def _describe(self, game_id: str, details: SessionDetails) -> str:
        extras = "".join(
            self._translate("session.extra", extra=self._name(f"{game_id}.{name}", code)) for name, code in details.extras
        )
        return self._translate(
            "session.description",
            session_type=self._name(f"{game_id}.session_type", details.session_type),
            track=self._name(f"{game_id}.track", details.track),
            extras=extras,
            network=self._translate("session.online" if details.online else "session.offline"),
        )

    def _name(self, prefix: str, code: str) -> str:
        return self._translate.lookup(f"{prefix}.{code}") or code

    def stopped(self, received: int, dropped: int, ignored: int, receive_errors: int) -> None:
        self._say(
            "record.stopped",
            received=self._number(received),
            dropped=self._number(dropped),
            ignored=self._number(ignored),
            errors=self._number(receive_errors),
        )

    def failed(self, error: BaseException) -> None:
        causes = error.exceptions if isinstance(error, BaseExceptionGroup) else (error,)
        self._say("record.failed", error="; ".join(str(cause) for cause in causes))

    def _number(self, value: int) -> str:
        return f"{value:,}".replace(",", self._translate("format.thousands_separator"))

    def _say(self, key: str, **params: object) -> None:
        self._emit(self._translate(key, **params))
