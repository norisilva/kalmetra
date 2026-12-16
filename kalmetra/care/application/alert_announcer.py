import logging
import time
from collections.abc import Callable, Sequence

from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.care.application.ports import SignalTranslator
from kalmetra.care.domain.alerts import Signal

log = logging.getLogger(__name__)

_MOST_FAILURES_TOLD = 10
_FAILURES_IN_A_ROW_THAT_STOP = 100  # about a second of the packets that matter, with none understood


class AlertAnnouncer:
    """Packet to translator to rules to sink. A failure in any of them is logged and never reaches the caller."""

    def __init__(self, translator: SignalTranslator, rules: AlertRules, clock: Callable[[], float] = time.time,
                 on_failure: Callable[[Exception], object] = lambda error: None,
                 on_stopped: Callable[[Exception], object] = lambda error: None,
                 listeners: Sequence[Callable[[list[Signal]], object]] = ()) -> None:
        self._translator = translator
        self._rules = rules
        self._clock = clock
        self._on_failure = on_failure
        self._on_stopped = on_stopped
        self._listeners = listeners
        self._failures_in_a_row = 0
        self._known_failures: set[tuple[str, type[Exception], str]] = set()

    def handle(self, received_at: float, packet: bytes) -> None:
        try:
            signals = self._translator.signals_of(received_at, packet)
        except Exception as error:
            self._failed("alert translator failed on a packet", error)
            self._failures_in_a_row += 1
            if self._failures_in_a_row == _FAILURES_IN_A_ROW_THAT_STOP:
                self._on_stopped(error)
            return
        if signals is None:
            return
        self._rules.heard(received_at)
        if not signals:
            return
        self._failures_in_a_row = 0
        for signal in signals:
            self.guard(self._rules.feed, [signal])  # one signal that breaks costs only itself
        for listener in self._listeners:  # after the rules: the sound comes first
            self.guard(listener, signals)

    def tick(self) -> None:
        self.guard(self._rules.tick, self._clock())

    def guard(self, action: Callable, *arguments: object) -> None:
        """Does it. A failure is told once and stops nothing else."""
        try:
            action(*arguments)
        except Exception as error:
            self._failed("alert rules or output failed", error)

    def _failed(self, where: str, error: Exception) -> None:
        # The other alerts go on, and a fault that comes with every packet is told only once.
        failure = (where, type(error), str(error)[:80])
        if failure in self._known_failures or len(self._known_failures) >= _MOST_FAILURES_TOLD:
            return
        self._known_failures.add(failure)
        log.debug(where, exc_info=error)  # whoever drives reads it in their language, from on_failure
        self._on_failure(error)
