import threading

from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.sound import sound_alert_sink, sounddevice_output
from kalmetra.care.adapters.sound.audio_output import OpenedOutput
from kalmetra.care.adapters.sound.sound_player import SoundPlayer
from kalmetra.care.domain.alerts import Alert, Topic
from kalmetra.care.domain.preferences import CarePreferences


class SoundAlerts:
    """The alerts as sounds. Says where they play, or why they do not, only while they are to be heard."""

    def __init__(self, wanted: CarePreferences, console: CareConsole) -> None:
        self._console = console
        self._volume = wanted.volume
        self._output_news: OpenedOutput | Exception | None = None  # the last one, told or not
        self._telling = threading.Lock()  # the news come from the thread of the sound
        self._player = SoundPlayer(sounddevice_output.SounddeviceOutput(), on_opened=self._output_changed,
                                   on_lost=self._output_changed)
        self._player.enabled = wanted.heard
        self._sink = sound_alert_sink.SoundAlertSink(self._player, wanted.volume)

    def announce(self, alert: Alert) -> None:
        self._sink.announce(alert)

    def end(self, topic: Topic) -> None:
        self._sink.end(topic)

    def start(self) -> None:
        self._player.start()

    def close(self) -> None:
        self._player.close()

    def counts(self) -> dict[str, int]:
        """What became of each sound since the recording opened."""
        return {outcome.value: count for outcome, count in self._player.log.counts().items()}

    def tick(self, playing: bool, enabled: bool) -> None:
        pass

    def apply(self, wanted: CarePreferences) -> None:
        if wanted.volume != self._volume:
            self._volume = wanted.volume
            self._sink.set_volume(wanted.volume)
        with self._telling:
            was_heard, self._player.enabled = self._player.enabled, wanted.heard
            if wanted.heard and not was_heard:
                self._tell_output()

    def _output_changed(self, news: OpenedOutput | Exception) -> None:
        with self._telling:
            self._output_news = news
            if self._player.enabled:
                self._tell_output()

    def _tell_output(self) -> None:
        if isinstance(self._output_news, OpenedOutput):
            self._console.sound_opened(self._output_news)
        elif self._output_news is not None:
            self._console.sound_lost(self._output_news)
