import functools
import queue
import threading
from collections.abc import Callable


class BackgroundPrinter:
    """Prints on its own thread: a Windows console paused by a mouse selection never holds up the recording."""

    def __init__(self, write: Callable[[str], object] = functools.partial(print, flush=True),
                 capacity: int = 1000) -> None:
        self._write = write
        self._lines: queue.Queue = queue.Queue(maxsize=capacity)
        self._thread = threading.Thread(target=self._run, name="kalmetra-console", daemon=True)
        self._thread.start()

    def __call__(self, line: str) -> None:
        try:
            self._lines.put_nowait(line)
        except queue.Full:
            pass  # a console paused for that long has lost the lines anyway; the recording goes on

    def flush(self, timeout: float) -> bool:
        printed = threading.Event()
        try:
            self._lines.put(printed, timeout=timeout)
        except queue.Full:
            return False
        return printed.wait(timeout)

    def _run(self) -> None:
        while True:
            item = self._lines.get()
            if isinstance(item, threading.Event):
                item.set()
            else:
                try:
                    self._write(item)
                except Exception:
                    pass  # a closed or unencodable output must not stop the lines after it
