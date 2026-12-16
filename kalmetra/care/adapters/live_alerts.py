from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.sound import sound_alert_sink, sounddevice_output
from kalmetra.care.adapters.sound.sound_player import SoundPlayer
from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.care.application.ports import SignalTranslator


class LiveAlerts:
    """The alerts of a recording, from its packets to the headset."""

    def __init__(self, translator: SignalTranslator, volume: int, console: CareConsole) -> None:
        self._player = SoundPlayer(sounddevice_output.SounddeviceOutput(), on_opened=console.sound_opened,
                                   on_lost=console.sound_lost)
        sink = sound_alert_sink.SoundAlertSink(self._player, volume)
        self._announcer = AlertAnnouncer(translator, AlertRules(sink), on_failure=console.alerts_failed,
                                         on_stopped=console.alerts_stopped)
        self.handle = self._announcer.handle
        self.tick = self._announcer.tick
        console.alerts_on()
        self._player.start()

    def close(self) -> None:
        self._player.close()
