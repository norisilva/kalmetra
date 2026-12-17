import pytest

from kalmetra import main as program
from kalmetra.adapters.inbound.cli.arguments import parse_command
from kalmetra.care.adapters.command_line import CareOptions, SoundTestOptions, add_care_command
from kalmetra.care.domain.preferences import CarePreferences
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


def test_recording_takes_the_options_of_care():
    assert parse("record").modules == {"care": CareOptions(enabled=True, sound=True, volume=None)}
    assert parse("record", "--screen-port", "9000").modules["care"].screen_port == 9000
    assert parse("record", "--no-care").modules["care"].enabled is False
    assert parse("record", "--no-sound", "--volume", "30").modules["care"] == CareOptions(sound=False, volume=30)


def test_an_option_of_one_run_comes_before_what_is_saved():
    saved = CarePreferences(volume=30, muted=frozenset({"blue_flag"}))
    assert CareOptions().over(saved) == saved
    assert CareOptions(volume=0).over(saved) == CarePreferences(volume=0, muted=frozenset({"blue_flag"}))
    assert CareOptions(sound=False).over(saved).sound is False
    assert CareOptions(sound=True).over(CarePreferences(sound=False)).sound is False


def test_another_module_adds_its_options_beside_those_of_care():
    def add_other(commands, translate):
        record = commands.choices["record"]
        record.add_argument("--other", action="store_true")
        record.add_module_options("other", lambda args: args.other)

    options = parse_command(["record", "--no-care", "--other"], ENGLISH, ["f1_25"], [add_care_command, add_other])
    assert options.modules == {"care": CareOptions(enabled=False), "other": True}


def test_the_core_command_line_knows_no_module_on_its_own():
    assert parse_command(["record"], ENGLISH, ["f1_25"]).modules == {}
