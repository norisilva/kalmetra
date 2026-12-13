import subprocess
import threading
from collections.abc import Callable

StartBackground = Callable[[list[str]], subprocess.Popen]


class BackgroundWork:
    """Idle-priority Kalmetra commands started while recording. Stopped with the recorder, they redo the work later."""

    def __init__(self, start: StartBackground) -> None:
        self._start = start
        self._running: list[subprocess.Popen] = []
        self._stopped = False
        self._lock = threading.Lock()  # the recording thread starts work while the main thread may be stopping it

    def run(self, arguments: list[str]) -> None:
        with self._lock:
            if self._stopped:
                return
            self._running = [process for process in self._running if process.poll() is None]
            self._running.append(self._start(arguments))

    def stop_all(self) -> None:
        with self._lock:
            self._stopped = True
            running, self._running = self._running, []
        for process in running:
            process.terminate()  # safe: recovery and indexing replace their output only when complete
        for process in running:
            process.wait()
