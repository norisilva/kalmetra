from typing import Protocol

from kalmetra.care.domain.alerts import Alert, Signal, Topic


class SignalTranslator(Protocol):
    def signals_of(self, received_at: float, packet: bytes) -> list[Signal] | None:
        """Empty when it tells the driver nothing.

        None for a packet that does not show the game running, such as a button press, which also comes while paused.
        """


class AlertSink(Protocol):
    def announce(self, alert: Alert) -> None:
        """Only queues and returns at once: it runs on the line that must never wait."""

    def end(self, topic: Topic) -> None:
        """The condition behind the alerts of this topic is over."""
