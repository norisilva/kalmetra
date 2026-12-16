from kalmetra.care.adapters.command_line import CareOptions
from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.live.board_sender import BoardSender
from kalmetra.care.adapters.sound.sound_alerts import SoundAlerts
from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_broadcast import AlertBroadcast
from kalmetra.care.application.alert_rules import AlertRules, AlertSwitches
from kalmetra.care.application.ports import AlertOutput, PreferenceStore, SignalTranslator
from kalmetra.care.application.preference_watch import PreferenceWatch
from kalmetra.care.domain.preferences import CarePreferences


class LiveAlerts:
    """The alerts of a recording, from its packets to the headset and the screen, as the driver wants them now."""

    def __init__(self, translator: SignalTranslator, store: PreferenceStore, saved: CarePreferences,
                 options: CareOptions, console: CareConsole, outputs: list[AlertOutput]) -> None:
        """`outputs`, the one that cannot wait first, are started and closed with it."""
        self._options = options
        self._console = console
        self._outputs = outputs
        self._wanted = options.over(saved)
        self._rules = AlertRules(AlertBroadcast(outputs), _switches(self._wanted))
        self._announcer = AlertAnnouncer(translator, self._rules, on_failure=console.alerts_failed,
                                         on_stopped=console.alerts_stopped)
        self.handle = self._announcer.handle
        self._watch = PreferenceWatch(store, saved)
        if self._wanted.heard:
            console.alerts_on()
        else:
            self._tell_not_heard()
        try:
            self._watch.start()
            for output in outputs:
                output.start()
        except RuntimeError:  # the computer is out of threads
            self.close()
            raise

    def tick(self) -> None:
        changed = self._watch.take_change()
        if changed is not None:
            try:
                self._apply(self._options.over(changed))
            except Exception as error:
                self._console.alerts_failed(error)
        self._announcer.tick()
        for output in self._outputs:
            output.tick(self._rules.playing, self._wanted.enabled)

    def close(self) -> None:
        self._watch.close()
        for output in self._outputs:
            output.close()

    def _apply(self, wanted: CarePreferences) -> None:
        before, self._wanted = self._wanted, wanted
        self._rules.switch(_switches(wanted))
        for output in self._outputs:
            output.apply(wanted)
        if not wanted.heard and (wanted.enabled, wanted.heard) != (before.enabled, before.heard):
            self._tell_not_heard()

    def _tell_not_heard(self) -> None:
        if not self._wanted.enabled:
            self._console.alerts_turned_off()
        elif not self._options.sound:
            self._console.alerts_without_sound()
        else:
            self._console.alerts_silent()


def live_alerts(translator: SignalTranslator, store: PreferenceStore, saved: CarePreferences, options: CareOptions,
                console: CareConsole, screen_port: int | None) -> LiveAlerts:
    outputs: list[AlertOutput] = [SoundAlerts(options.over(saved), console)] if options.sound else []
    if screen_port is not None:
        outputs.append(BoardSender(screen_port))  # after the sounds, which may fail to be made
    return LiveAlerts(translator, store, saved, options, console, outputs)


def _switches(wanted: CarePreferences) -> AlertSwitches:
    return AlertSwitches(wanted.enabled, wanted.muted)
