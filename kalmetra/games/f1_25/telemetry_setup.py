import os
import re
from collections.abc import Callable
from pathlib import Path

from kalmetra.domain.settings import GameSetupFailed, GameSetupOutcome

SETTINGS_IN_DOCUMENTS = Path("My Games", "F1 25", "hardwaresettings", "hardware_settings_config.xml")
GAME_PROCESS = "F1_25.exe"
_UDP_LINE = re.compile(r"<udp\b[^>]*/>")
_ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')


class F125TelemetrySetup:
    """Sets the game's UDP telemetry the way EA documents it: the <udp .../> line of its settings file."""

    def __init__(self, settings_file: Path, game_running: Callable[[], bool]) -> None:
        self.settings_file = settings_file
        self.backup_file = settings_file.with_name(settings_file.name + ".kalmetra-backup")
        self._game_running = game_running

    @classmethod
    def in_documents(cls, documents: Path, game_running: Callable[[], bool]) -> "F125TelemetrySetup":
        return cls(documents / SETTINGS_IN_DOCUMENTS, game_running)

    def configure(self, port: int) -> GameSetupOutcome:
        if not self.settings_file.exists():
            return GameSetupOutcome.NOT_FOUND
        if self._game_running():
            return GameSetupOutcome.GAME_RUNNING  # the game writes its settings back on exit, undoing the change
        try:
            original_bytes = self.settings_file.read_bytes()
        except OSError as error:
            raise GameSetupFailed(str(error)) from error
        try:
            original = original_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return GameSetupOutcome.UNEXPECTED_FILE
        lines = _UDP_LINE.findall(original)
        if len(lines) != 1:
            return GameSetupOutcome.UNEXPECTED_FILE
        changed = original.replace(lines[0], _set(lines[0], port))
        if changed == original:
            return GameSetupOutcome.ALREADY_SET
        try:
            if not self.backup_file.exists():
                _write_whole(self.backup_file, original_bytes)
            _write_whole(self.settings_file, changed.encode("utf-8"))
        except OSError as error:
            raise GameSetupFailed(str(error)) from error
        return GameSetupOutcome.CHANGED


def _write_whole(target: Path, content: bytes) -> None:
    """A crash or power cut leaves the old file or the new one, never a cut one."""
    draft = target.with_name(target.name + ".kalmetra-tmp")
    try:
        with draft.open("wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(draft, target)
    except OSError:
        draft.unlink(missing_ok=True)
        raise


def _set(line: str, port: int) -> str:
    wanted = {"enabled": "true", "broadcast": "false", "ip": "127.0.0.1", "port": str(port), "sendRate": "60",
              "format": "2026"}
    present = dict(_ATTRIBUTE.findall(line))
    line = _ATTRIBUTE.sub(lambda match: f'{match[1]}="{wanted.get(match[1], match[2])}"', line)
    missing = "".join(f' {name}="{value}"' for name, value in wanted.items() if name not in present)
    return line[:-2].rstrip() + missing + " />" if missing else line
