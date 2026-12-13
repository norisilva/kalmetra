from collections.abc import Callable
from pathlib import Path

from kalmetra.domain.recording import RecordedSession, RecordingKey
from kalmetra.i18n.translator import Translator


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

    def port_unavailable(self, port: int, error: OSError) -> None:
        self._say("record.port_in_use", port=port, error=error.strerror or error)

    def recovered(self, path: Path) -> None:
        self._say("record.recovered", file=path.name)

    def recovery_in_use(self, path: Path) -> None:
        self._say("record.recovery_in_use", file=path.name)

    def recovery_failed(self, path: Path, error: Exception) -> None:
        self._say("record.recovery_failed", file=path.name, error=error)

    def recording_started(self, key: RecordingKey) -> None:
        self._say("record.session_started", session_id=key.session_label, game=self._translate(f"game.{key.game_id}"))

    def recording_saved(self, session: RecordedSession) -> None:
        self._say(
            "record.session_saved",
            file=Path(session.location).name,
            packets=self._number(session.packet_count),
            duration=format_duration(session.duration),
            reason=self._translate(f"record.reason.{session.end_reason.value}"),
        )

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
