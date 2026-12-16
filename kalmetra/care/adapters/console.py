from collections.abc import Callable

from kalmetra.care.adapters.sound.audio_output import OpenedOutput, SoundLibraryMissing


class CareConsole:
    def __init__(self, translate: Callable[..., str], emit: Callable[[str], object]) -> None:
        self._translate = translate
        self._emit = emit

    def alerts_on(self) -> None:
        self._emit(self._translate("care.console.alerts_on"))

    def alerts_silent(self) -> None:
        self._emit(self._translate("care.console.alerts_silent"))

    def alerts_off(self) -> None:
        self._emit(self._translate("care.console.alerts_off"))

    def alerts_turned_off(self) -> None:
        self._emit(self._translate("care.console.alerts_turned_off"))

    def alerts_without_sound(self) -> None:
        self._emit(self._translate("care.console.alerts_without_sound"))

    def screen_unavailable(self, port: int) -> None:
        self._emit(self._translate("care.console.screen_unavailable", port=port))

    def sound_opened(self, output: OpenedOutput) -> None:
        self._emit(self._translate("care.console.sound_opened", device=output.device))

    def sound_lost(self, error: Exception) -> None:
        missing = isinstance(error, SoundLibraryMissing)
        self._emit(self._translate("care.sound_test.library_missing") if missing
                   else self._translate("care.console.sound_lost", error=error))

    def break_suggested(self, minutes: int) -> None:
        self._emit(self._translate("care.console.break_suggested", minutes=minutes))

    def alerts_failed(self, error: Exception) -> None:
        self._emit(self._translate("care.console.alerts_failed", error=error))

    def alerts_stopped(self, error: Exception) -> None:
        self._emit(self._translate("care.console.alerts_stopped", error=error))
