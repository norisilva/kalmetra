import pytest

from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.sound.audio_output import OpenedOutput, SoundLibraryMissing, SoundUnavailable
from kalmetra.i18n.translator import load_translator


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_every_message_is_in_the_language_files_and_says_what_to_do(language):
    lines = []
    console = CareConsole(load_translator(language, ["kalmetra.care.locales"]), lines.append)
    console.alerts_on()
    console.sound_opened(OpenedOutput("Headset", 0.02))
    console.sound_lost(SoundUnavailable("unplugged"))
    console.sound_lost(SoundLibraryMissing("no module"))
    console.alerts_failed(RuntimeError("a bug"))
    console.alerts_stopped(RuntimeError("another bug"))
    console.alerts_off()
    console.alerts_silent()
    console.alerts_turned_off()
    console.alerts_without_sound()
    console.screen_unavailable(8720)
    assert len(lines) == 11 and not [line for line in lines if line.startswith("care.")]
    assert "--no-care" in lines[0] and "--no-sound" in lines[0]
    assert "Headset" in lines[1]
    assert "unplugged" in lines[2]
    assert "kalmetra[care]" in lines[3]
    assert "a bug" in lines[4]
    assert "another bug" in lines[5]
    assert lines[4].split(":")[0] != lines[5].split(":")[0]
