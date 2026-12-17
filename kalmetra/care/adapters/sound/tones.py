import functools
import math
from array import array
from dataclasses import dataclass

from kalmetra.care.domain.alerts import Side

SAMPLE_RATE = 48_000
CHANNELS = 2
FRAME_BYTES = 2 * CHANNELS  # 16 bits a channel
PEAK = 28_000  # of 32 767: full volume stays below clipping
RAMP_SECONDS = 0.005  # a tone that starts or stops at once clicks in the ear


@dataclass(frozen=True)
class Beep:
    frequencies: tuple[float, ...]  # more than one is a chord
    seconds: float
    pause_after: float = 0.0
    fades: bool = False


def render(beeps: tuple[Beep, ...], side: Side, volume: int) -> bytes:
    peak = PEAK * min(max(volume, 0), 100) / 100
    ear = array("h", [int(peak * level) for level in _waveform(beeps)])
    frames = array("h", bytes(len(ear) * FRAME_BYTES))
    if side is not Side.RIGHT:
        frames[::2] = ear
    if side is not Side.LEFT:
        frames[1::2] = ear
    return frames.tobytes()


def silence(seconds: float) -> bytes:
    return bytes(round(seconds * SAMPLE_RATE) * FRAME_BYTES)


@functools.cache  # the sines are the slow part, and the same at every volume
def _waveform(beeps: tuple[Beep, ...]) -> array:
    waveform = array("d")
    for beep in beeps:
        waveform.extend(_levels(beep))
        waveform.extend([0.0] * round(beep.pause_after * SAMPLE_RATE))
    return waveform


def _levels(beep: Beep) -> list[float]:
    count, ramp = round(beep.seconds * SAMPLE_RATE), RAMP_SECONDS * SAMPLE_RATE
    steps = [2 * math.pi * frequency / SAMPLE_RATE for frequency in beep.frequencies]
    levels = []
    for i in range(count):
        level = min(1.0, i / ramp, (count - 1 - i) / ramp)
        if beep.fades:
            level *= math.exp(-3 * i / count)
        levels.append(level * sum(math.sin(step * i) for step in steps) / len(steps))
    return levels
