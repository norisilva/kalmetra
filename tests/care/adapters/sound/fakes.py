import threading

from kalmetra.care.adapters.sound.audio_output import OpenedOutput, SoundUnavailable
from kalmetra.care.domain.alerts import Alert, Side, Topic


def an_alert(key: str = "blue_flag", priority: int = 2, at: float = 100.0, deadline: float = 1.0,
             side: Side = Side.BOTH) -> Alert:
    return Alert(Topic.FLAG, f"care.alert.{key}", priority, at, at + deadline, side)


class FakeOutput:
    """Keeps what is written. `step` runs after each write, as time passing while the device plays it."""

    def __init__(self, open_errors: list[SoundUnavailable] | None = None, step=lambda: None) -> None:
        self.written: list[bytes] = []
        self.open_errors = list(open_errors or [])
        self.write_errors: list[SoundUnavailable] = []
        self.opened = 0
        self.closed = 0
        self.idled = 0
        self.abandoned = 0
        self.idle_writes = True
        self.may_open = threading.Event()
        self.may_open.set()
        self._step = step

    def open(self) -> OpenedOutput:
        self.may_open.wait(5)
        if self.open_errors:
            raise self.open_errors.pop(0)
        self.opened += 1
        return OpenedOutput("Headset", 0.02)

    def write(self, samples: bytes) -> None:
        if self.write_errors:
            raise self.write_errors.pop(0)
        self.written.append(bytes(samples))
        self._step()

    def idle(self) -> bool:
        if self.idle_writes and self.write_errors:
            raise self.write_errors.pop(0)
        self.idled += 1
        return self.idle_writes

    def close(self) -> None:
        self.closed += 1

    def abandon(self) -> None:
        self.abandoned += 1
