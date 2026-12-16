from typing import Protocol

from kalmetra.care.domain.alerts import Alert, Signal, Topic
from kalmetra.care.domain.preferences import CarePreferences


class PreferencesUnavailable(Exception):
    """They cannot be read or written now."""


class PreferencesDamaged(PreferencesUnavailable):
    """What was saved makes no sense. Saving again repairs it."""


class PreferenceStore(Protocol):
    def load(self, wait: float = 2.0) -> CarePreferences | None:
        """None when nothing was saved. `wait` is how many seconds another program may keep it waiting."""

    def save(self, preferences: CarePreferences) -> None: ...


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


class AlertOutput(AlertSink, Protocol):
    """Where the alerts of a recording go: the headset, a screen. Another is another one of these."""

    def start(self) -> None: ...

    def apply(self, wanted: CarePreferences) -> None:
        """The driver changed the preferences."""

    def tick(self, playing: bool, enabled: bool) -> None:
        """About every 50 ms. `playing`: the game is sending. `enabled`: the alerts are on."""

    def close(self) -> None: ...


class SignalOutput(Protocol):
    """Where the signals go as the game tells them, before any rule of the alerts."""

    def hear(self, signals: list[Signal]) -> None:
        """Returns at once: it runs on the line that must never wait."""

    def tick(self, playing: bool, enabled: bool) -> None:
        """As in `AlertOutput`."""

    def close(self) -> None: ...
