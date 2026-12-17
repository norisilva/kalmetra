from collections.abc import Callable, Sequence

from kalmetra.care.application.ports import AlertSink
from kalmetra.care.domain.alerts import Alert, Topic


class AlertBroadcast:
    """One sink made of many. One that fails never silences another, and its failure is still raised."""

    def __init__(self, sinks: Sequence[AlertSink]) -> None:
        self._sinks = sinks

    def announce(self, alert: Alert) -> None:
        self._tell_all(lambda sink: sink.announce(alert))

    def end(self, topic: Topic) -> None:
        self._tell_all(lambda sink: sink.end(topic))

    def _tell_all(self, tell: Callable[[AlertSink], None]) -> None:
        failure: Exception | None = None
        for sink in self._sinks:
            try:
                tell(sink)
            except Exception as error:
                failure = failure or error
        if failure is not None:
            raise failure
