from kalmetra.care.adapters.sound.audio_output import SoundLibraryMissing, SoundUnavailable
from kalmetra.care.adapters.sound.sound_table import SOUNDS, samples_of
from kalmetra.care.adapters.sound.sound_test import run_sound_test
from kalmetra.care.adapters.sound.tones import render
from kalmetra.care.domain.alerts import Side
from kalmetra.i18n.translator import load_translator
from tests.care.adapters.sound.fakes import FakeOutput

ENGLISH = load_translator("en", ["kalmetra.care.locales"])
PORTUGUESE = load_translator("pt-BR", ["kalmetra.care.locales"])


def run(output, every_sound=False, translate=ENGLISH, volume=70):
    lines = []
    code = run_sound_test(output, translate, lines.append, volume, every_sound)
    return code, lines


def test_it_plays_left_then_right_and_says_which_before_each():
    output = FakeOutput()
    said_when_written = []
    lines = []
    output._step = lambda: said_when_written.append(lines[-1])
    assert run_sound_test(output, ENGLISH, lines.append, 70, False) == 0
    beep = SOUNDS["blue"]
    left, right = (next(i for i, block in enumerate(output.written) if block.startswith(render(beep, side, 70)))
                   for side in (Side.LEFT, Side.RIGHT))
    assert left < right
    assert (said_when_written[left], said_when_written[right]) == ("Beep in the left ear", "Beep in the right ear")
    assert "Headset" in lines[0]
    assert output.closed == 1


def test_it_plays_every_sound_with_its_name_when_asked():
    output = FakeOutput()
    _, few = run(FakeOutput())
    code, lines = run(output, every_sound=True)
    assert code == 0
    assert len(lines) == len(few) + len(SOUNDS)
    for sound in SOUNDS:
        assert any(block.startswith(samples_of(sound, Side.BOTH, 70)) for block in output.written)


def test_it_speaks_the_language_chosen():
    assert "Bipe no ouvido esquerdo" in run(FakeOutput(), translate=PORTUGUESE)[1]


def test_every_line_exists_in_both_languages():
    for translate in (ENGLISH, PORTUGUESE):
        assert not [line for line in run(FakeOutput(), True, translate)[1] if "care." in line]


def test_it_says_how_to_get_the_sound_when_the_library_is_missing():
    code, lines = run(FakeOutput(open_errors=[SoundLibraryMissing("x")]))
    assert code == 1
    assert "kalmetra[care]" in lines[-1]


def test_it_says_why_when_there_is_no_output():
    output = FakeOutput(open_errors=[SoundUnavailable("no device")])
    code, lines = run(output)
    assert code == 1
    assert "no device" in lines[-1]


def test_an_output_lost_half_way_ends_the_test_with_the_reason():
    output = FakeOutput()
    output.write_errors = [SoundUnavailable("unplugged")]
    code, lines = run(output)
    assert code == 1 and "unplugged" in lines[-1]
    assert output.closed == 1
