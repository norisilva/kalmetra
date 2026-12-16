import pytest

from kalmetra import main as program
from kalmetra.adapters.inbound.cli.arguments import parse_command
from kalmetra.care.adapters.command_line import SoundTestOptions, add_care_command
from kalmetra.i18n.translator import load_translator

ENGLISH = load_translator("en", program.LOCALE_PACKAGES)


def parse(*argv):
    return parse_command(list(argv), ENGLISH, ["f1_25"], [add_care_command])


def test_the_sound_test_command():
    assert parse("care", "sound-test") == SoundTestOptions(volume=70, every_sound=False)
    assert parse("care", "sound-test", "--all", "--volume", "0") == SoundTestOptions(volume=0, every_sound=True)


@pytest.mark.parametrize("volume", ["101", "-1", "loud", "7.5"])
def test_a_volume_out_of_range_is_refused_with_the_reason(capsys, volume):
    with pytest.raises(SystemExit):
        parse("care", "sound-test", f"--volume={volume}")
    assert "use 0 to 100" in capsys.readouterr().err


def test_care_alone_asks_for_a_command(capsys):
    with pytest.raises(SystemExit):
        parse("care")
    assert "sound-test" in capsys.readouterr().err


def test_the_program_runs_it(monkeypatch):
    ran = []
    monkeypatch.setattr(program, "care_sound_test", lambda options, translate: ran.append(options) or 0)
    assert program.main(["care", "sound-test", "--all"]) == 0
    assert ran == [SoundTestOptions(volume=70, every_sound=True)]
