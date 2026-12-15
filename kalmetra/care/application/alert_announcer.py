import logging
import time
from collections.abc import Callable

from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.care.application.ports import SignalTranslator

log = logging.getLogger(__name__)


class AlertAnnouncer:
    """Packet to translator to rules to sink. A failure in any of them is logged and never reaches the caller."""

    def __init__(self, translator: SignalTranslator, rules: AlertRules, clock: Callable[[], float] = time.time) -> None:
        self._translator = translator
        self._rules = rules
        self._clock = clock

    def handle(self, received_at: float, packet: bytes) -> None:
        try:
            signals = self._translator.signals_of(received_at, packet)
        except Exception:
            log.exception("alert translator failed on a packet")
            return
        if signals is None:
            return
        self._rules.heard(received_at)
        for signal in signals:
            self._guarded(self._rules.feed, [signal])  # one signal that breaks costs only itself

    def tick(self) -> None:
        self._guarded(self._rules.tick, self._clock())

    @staticmethod
    def _guarded(action: Callable, argument: object) -> None:
        try:
            action(argument)
        except Exception:
            log.exception("alert rules or sink failed")
