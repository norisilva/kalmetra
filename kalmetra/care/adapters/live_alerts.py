import time
from collections.abc import Callable, Sequence

from kalmetra.care.adapters.command_line import CareOptions
from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.live.board_sender import BoardSender
from kalmetra.care.adapters.live.signal_sender import SignalSender
from kalmetra.care.adapters.sound.sound_alerts import SoundAlerts
from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_broadcast import AlertBroadcast
from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.care.application.alert_switches import AlertSwitches
from kalmetra.care.application.break_reminder import BreakReminder
from kalmetra.care.application.ports import AlertOutput, PreferenceStore, SignalOutput, SignalTranslator
from kalmetra.care.application.preference_watch import PreferenceWatch
from kalmetra.care.domain.alerts import Topic
from kalmetra.care.domain.preferences import CarePreferences


class LiveAlerts:
    """The alerts of a recording, from its packets to the headset and the screen, as the driver wants them now."""

    def __init__(self, translator: SignalTranslator, store: PreferenceStore, saved: CarePreferences,
                 options: CareOptions, console: CareConsole, outputs: list[AlertOutput],
                 signal_outputs: Sequence[SignalOutput] = (), clock: Callable[[], float] = time.time) -> None:
        """`outputs`, the one that cannot wait first, are started and closed with it."""
        self._clock = clock
        self._options = options
        self._console = console
        self._outputs = outputs
        self._signal_outputs = signal_outputs
        self._wanted = options.over(saved)
        self._rules = AlertRules(AlertBroadcast(outputs), AlertSwitches.wanted(self._wanted))
        self._breaks = BreakReminder(self._wanted.break_every)
        self._announcer = AlertAnnouncer(translator, self._rules, clock, on_failure=console.alerts_failed,
                                         on_stopped=console.alerts_stopped,
                                         listeners=[*(output.hear for output in signal_outputs), self._breaks.hear])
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
        self._announcer.guard(self._suggest_break, self._clock())
        for output in (*self._outputs, *self._signal_outputs):
            self._announcer.guard(output.tick, self._rules.playing, self._wanted.enabled)

    def close(self) -> None:
        self._watch.close()
        for output in (*self._outputs, *self._signal_outputs):
            self._announcer.guard(output.close)

    def _apply(self, wanted: CarePreferences) -> None:
        before, self._wanted = self._wanted, wanted
        self._rules.switch(AlertSwitches.wanted(wanted))
        self._breaks.every = wanted.break_every
        for output in self._outputs:
            output.apply(wanted)
        if not wanted.heard and (wanted.enabled, wanted.heard) != (before.enabled, before.heard):
            self._tell_not_heard()

    def _suggest_break(self, now: float) -> None:
        if not self._rules.switches.allow("break_reminder"):
            return
        minutes = self._breaks.minutes_due(now)
        if minutes is not None:
            self._console.break_suggested(minutes)
            self._rules.announce("break_reminder", Topic.BREAK_REMINDER, now)

    def _tell_not_heard(self) -> None:
        if not self._wanted.enabled:
            self._console.alerts_turned_off()
        elif not self._options.sound:
            self._console.alerts_without_sound()
        else:
            self._console.alerts_silent()


def live_alerts(translator: SignalTranslator, store: PreferenceStore, saved: CarePreferences, options: CareOptions,
                console: CareConsole, screen_port: int | None) -> LiveAlerts:
    sound = SoundAlerts(options.over(saved), console) if options.sound else None
    outputs: list[AlertOutput] = [sound] if sound else []
    signal_outputs: list[SignalOutput] = []
    if screen_port is not None:  # after the sounds, which may fail to be made
        outputs.append(BoardSender(screen_port, sound_counts=sound and sound.counts))
        signal_outputs.append(SignalSender(screen_port))
    return LiveAlerts(translator, store, saved, options, console, outputs, signal_outputs)
