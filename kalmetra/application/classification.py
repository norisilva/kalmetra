import logging

from kalmetra.application.ports import SessionClassifier
from kalmetra.domain.recording import SessionDetails

_log = logging.getLogger(__name__)


class FailSafeClassifier:
    """A classifier that fails leaves the session unclassified; it never costs the session its recording."""

    def __init__(self, classifier: SessionClassifier, session_label: str) -> None:
        self._classifier: SessionClassifier | None = classifier
        self._session_label = session_label

    def observe(self, packet: bytes) -> None:
        if self._classifier is None:
            return
        try:
            self._classifier.observe(packet)
        except Exception:
            self._give_up()

    def details(self) -> SessionDetails | None:
        if self._classifier is None:
            return None
        try:
            return self._classifier.details()
        except Exception:
            self._give_up()
            return None

    def _give_up(self) -> None:
        _log.exception("could not classify session %s", self._session_label)  # once: classification stops here
        self._classifier = None
