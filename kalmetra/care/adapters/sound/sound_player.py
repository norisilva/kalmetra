import logging
import threading
import time
from collections.abc import Callable

from kalmetra.care.adapters.sound.audio_output import AudioOutput, OpenedOutput, OutputChanged, SoundLibraryMissing
from kalmetra.care.adapters.sound.playback_log import Outcome, PlaybackLog
from kalmetra.care.adapters.sound.playback_queue import PlaybackQueue, SoundRequest
from kalmetra.care.adapters.sound.tones import silence
from kalmetra.care.domain.alerts import Alert

log = logging.getLogger(__name__)

GAP = silence(0.065)  # between two sounds, so they are heard as two


class SoundPlayer:
    """Plays one sound at a time on its own thread and never cuts one short.

    The output stays open in between: opening it for each beep would make every beep late.
    """

    def __init__(self, output: AudioOutput, clock: Callable[[], float] = time.time, retry_after: float = 2.0,
                 idle_wait: float = 0.005, on_opened: Callable[[OpenedOutput], object] = lambda output: None,
                 on_lost: Callable[[Exception], object] = lambda error: None) -> None:
        self.enabled = True
        self.log = PlaybackLog()
        self.opened: OpenedOutput | None = None
        self._output = output
        self._clock = clock
        self._retry_after = retry_after
        self._idle_wait = idle_wait
        self._queue = PlaybackQueue()
        self._lost = False
        self._on_opened = on_opened
        self._on_lost = on_lost
        self._told_playing: bool | None = None  # what the listeners know, so each change is told once
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._run, name="kalmetra-care-sound", daemon=True)

    @property
    def running(self) -> bool:
        return self._thread.is_alive()

    def start(self) -> None:
        self._thread.start()

    def close(self, timeout: float = 1.0) -> None:
        self._stop.set()
        self._wake.set()
        if self.running:
            self._thread.join(timeout)
            if self.running:
                self._output.abandon()

    def play(self, samples: bytes, alert: Alert) -> None:
        """Only queues and returns, from any thread."""
        if not self.enabled:
            self.log.add(alert, self._clock(), Outcome.MUTED)
        elif self._lost:
            self.log.add(alert, self._clock(), Outcome.NO_OUTPUT)
        else:
            refused = self._queue.offer(SoundRequest(samples, alert))
            self._wake.set()
            if refused is not None:
                self.log.add(refused.alert, self._clock(), Outcome.QUEUE_FULL)
            if self._lost:  # lost since the check above: nobody is left to play it
                self._drop_waiting()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                opened = self._output.open()
                self._lost = False
                self.opened = opened
                self._feed()
            except SoundLibraryMissing as error:
                self._lose_output(error)
                return
            except OutputChanged:
                self._told_playing = None
                continue  # nothing is lost: the sounds waiting go to the new output
            except Exception as error:  # whatever a sound driver does, the next try may work
                self._lose_output(error)
            finally:
                self._close_output()
            self._stop.wait(self._retry_after)

    def _feed(self) -> None:
        while not self._stop.is_set():
            request = self._next_request()
            if request is None:
                if self._output.idle():
                    self._tell_playing()
                self._wake.wait(self._idle_wait)
                self._wake.clear()  # before looking at the queue again, so no sound is left waiting
            else:
                self._play(request)

    def _next_request(self) -> SoundRequest | None:
        now = self._clock()
        for expired in self._queue.drop_expired(now):
            self.log.add(expired.alert, now, Outcome.EXPIRED)
        return self._queue.pop()

    def _play(self, request: SoundRequest) -> None:
        handed_over_at = self._clock()  # the write returns only when the sound is almost over
        if not self.enabled:
            self.log.add(request.alert, handed_over_at, Outcome.MUTED)
            return
        try:
            self._output.write(request.samples + GAP)
        except Exception:
            self.log.add(request.alert, handed_over_at, Outcome.NO_OUTPUT)
            raise
        self._tell_playing()
        self.log.add(request.alert, handed_over_at, Outcome.PLAYED)

    def _lose_output(self, error: Exception) -> None:
        self._lost = True
        self._drop_waiting()
        self.opened = None
        if self._told_playing is not False:
            self._told_playing = False
            self._tell(self._on_lost, error)

    def _tell_playing(self) -> None:
        if not self._told_playing:  # only once it plays: some outputs open and then fail
            self._told_playing = True
            self._tell(self._on_opened, self.opened)

    @staticmethod
    def _tell(listener: Callable, news: object) -> None:
        try:
            listener(news)
        except Exception as error:
            log.debug("telling about the sound output failed", exc_info=error)

    def _drop_waiting(self) -> None:
        while (request := self._queue.pop()) is not None:
            self.log.add(request.alert, self._clock(), Outcome.NO_OUTPUT)

    def _close_output(self) -> None:
        try:
            self._output.close()
        except Exception as error:
            log.debug("the sound output failed to close", exc_info=error)
