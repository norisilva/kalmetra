import logging
import threading
from collections import deque

from kalmetra.care.application.ports import PreferenceStore
from kalmetra.care.domain.preferences import CarePreferences

log = logging.getLogger(__name__)


class PreferenceWatch:
    """Looks for saved changes on a thread of its own: a slow disk must not make an alert late."""

    def __init__(self, store: PreferenceStore, known: CarePreferences, every: float = 1.0) -> None:
        self._store = store
        self._known = known
        self._every = every
        self._latest: deque[CarePreferences] = deque(maxlen=1)  # put and taken on two threads
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="kalmetra-care-preferences", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(0.5)

    def take_change(self) -> CarePreferences | None:
        """The latest change since the last call."""
        try:
            return self._latest.pop()
        except IndexError:
            return None

    def _run(self) -> None:
        while not self._stop.wait(self._every):
            try:
                saved = self._store.load()
            except Exception as error:
                log.debug("the preferences could not be read", exc_info=error)
                continue
            if saved is not None and saved != self._known:  # a file gone for a moment changes nothing
                self._known = saved
                self._latest.append(saved)
