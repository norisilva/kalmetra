import threading
from collections.abc import Callable

from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.sound import sound_alert_sink, sounddevice_output
from kalmetra.care.adapters.sound.audio_output import OpenedOutput
from kalmetra.care.adapters.sound.sound_player import SoundPlayer
from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_rules import AlertRules, AlertSwitches
from kalmetra.care.application.ports import PreferenceStore, SignalTranslator
from kalmetra.care.application.preference_watch import PreferenceWatch
from kalmetra.care.domain.preferences import CarePreferences


class LiveAlerts:
    """The alerts of a recording, from its packets to the headset, as the driver wants them now."""

    def __init__(self, translator: SignalTranslator, store: PreferenceStore, saved: CarePreferences,
                 for_this_run: Callable[[CarePreferences], CarePreferences], console: CareConsole) -> None:
        self._for_this_run = for_this_run
        wanted = for_this_run(saved)
        self._volume = wanted.volume
        self._console = console
        self._output_news: OpenedOutput | Exception | None = None  # the last one, told or not
        self._telling = threading.Lock()  # the news come from the thread of the sound
        self._player = SoundPlayer(sounddevice_output.SounddeviceOutput(), on_opened=self._output_changed,
                                   on_lost=self._output_changed)
        self._sink = sound_alert_sink.SoundAlertSink(self._player, wanted.volume)
        self._rules = AlertRules(self._sink)
        self._announcer = AlertAnnouncer(translator, self._rules, on_failure=console.alerts_failed,
                                         on_stopped=console.alerts_stopped)
        self.handle = self._announcer.handle
        self._watch = PreferenceWatch(store, saved)
        self._wanted = wanted
        self._apply(wanted)
        (console.alerts_on if wanted.heard else console.alerts_silent)()
        try:
            self._watch.start()
            self._player.start()
        except RuntimeError:  # the computer is out of threads
            self.close()
            raise

    def tick(self) -> None:
        changed = self._watch.take_change()
        if changed is not None:
            try:
                self._apply(self._for_this_run(changed))
            except Exception as error:
                self._console.alerts_failed(error)
        self._announcer.tick()

    def close(self) -> None:
        self._watch.close()
        self._player.close()

    def _apply(self, wanted: CarePreferences) -> None:
        if wanted.volume != self._volume:
            self._volume = wanted.volume
            self._sink.set_volume(wanted.volume)
        self._rules.switch(AlertSwitches(wanted.enabled, wanted.muted))
        with self._telling:
            before, self._wanted = self._wanted, wanted
            self._player.enabled = wanted.heard
            if (wanted.enabled, wanted.heard) != (before.enabled, before.heard):
                self._tell_what_changed()

    def _tell_what_changed(self) -> None:
        if not self._wanted.enabled:
            self._console.alerts_turned_off()
        elif not self._wanted.heard:
            self._console.alerts_silent()
        else:
            self._tell_output()

    def _output_changed(self, news: OpenedOutput | Exception) -> None:
        with self._telling:
            self._output_news = news
            if self._wanted.heard:
                self._tell_output()

    def _tell_output(self) -> None:
        if isinstance(self._output_news, OpenedOutput):
            self._console.sound_opened(self._output_news)
        elif self._output_news is not None:
            self._console.sound_lost(self._output_news)
