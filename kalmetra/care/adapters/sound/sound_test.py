from collections.abc import Callable

from kalmetra.care.adapters.sound.audio_output import AudioOutput, SoundLibraryMissing, SoundUnavailable
from kalmetra.care.adapters.sound.sound_table import SOUNDS
from kalmetra.care.adapters.sound.tones import render, silence
from kalmetra.care.domain.alerts import Side

PAUSE = silence(0.8)


def run_sound_test(output: AudioOutput, translate: Callable[..., str], say: Callable[[str], object], volume: int,
                   every_sound: bool) -> int:
    try:
        opened = output.open()
        say(translate("care.sound_test.output", device=opened.device))
        say(translate("care.sound_test.speakers"))
        for side in (Side.LEFT, Side.RIGHT):
            say(translate(f"care.sound_test.{side.value}"))
            output.write(render(SOUNDS["blue"], side, volume) + PAUSE)
        for name, beeps in SOUNDS.items() if every_sound else ():
            say(translate(f"care.sound.{name}"))
            output.write(render(beeps, Side.BOTH, volume) + PAUSE)
    except SoundLibraryMissing:
        say(translate("care.sound_test.library_missing"))
        return 1
    except SoundUnavailable as error:
        say(translate("care.sound_test.unavailable", error=error))
        return 1
    finally:
        output.close()
    return 0
