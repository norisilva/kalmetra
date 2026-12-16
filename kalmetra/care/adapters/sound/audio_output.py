from dataclasses import dataclass
from typing import Protocol


class SoundUnavailable(Exception):
    """There is no output now; there may be one later."""


class SoundLibraryMissing(SoundUnavailable):
    """This installation cannot play sound, so trying again is no use."""


class OutputChanged(SoundUnavailable):
    """The system now plays somewhere else, such as a headset just plugged in: open again to follow it."""


@dataclass(frozen=True)
class OpenedOutput:
    device: str
    latency: float  # seconds from a block handed over to the ear with the output full, as it tells it


class AudioOutput(Protocol):
    """Plays 16-bit stereo at 48 kHz. Every failure is a SoundUnavailable."""

    def open(self) -> OpenedOutput: ...

    def write(self, samples: bytes) -> None:
        """Returns once the output has taken all the samples, close to the end of a sound."""

    def idle(self) -> bool:
        """Called often while there is nothing to play: keeps the output ready. Never waits.

        True when the output took something, which shows that it works.
        """

    def close(self) -> None:
        """Lets what was written finish playing. Closing twice does nothing."""

    def abandon(self) -> None:
        """The program is leaving while a write is stuck: nothing may be closed under it. Never waits."""
