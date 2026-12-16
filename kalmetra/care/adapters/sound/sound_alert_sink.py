from kalmetra.care.adapters.sound.sound_player import SoundPlayer
from kalmetra.care.adapters.sound.sound_table import SOUND_OF_ALERT, SOUNDS
from kalmetra.care.adapters.sound.tones import render
from kalmetra.care.domain.alerts import Alert, Side, Topic


class SoundAlertSink:
    def __init__(self, player: SoundPlayer, volume: int) -> None:
        self._player = player
        self.set_volume(volume)

    def set_volume(self, volume: int) -> None:
        # All made here, before any is asked for: making one takes far longer than an alert may wait.
        self._samples = {(name, side): render(beeps, side, volume) for name, beeps in SOUNDS.items() for side in Side}

    def announce(self, alert: Alert) -> None:
        self._player.play(self._samples[SOUND_OF_ALERT[alert.text_key], alert.side], alert)

    def end(self, topic: Topic) -> None:
        pass  # a beep tells that something began; only a screen shows that it is over
