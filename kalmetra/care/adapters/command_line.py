import argparse
from collections.abc import Callable
from dataclasses import dataclass

DEFAULT_VOLUME = 70


@dataclass(frozen=True)
class CareOptions:
    enabled: bool = True
    sound: bool = True
    volume: int = DEFAULT_VOLUME


@dataclass(frozen=True)
class SoundTestOptions:
    volume: int
    every_sound: bool


def add_care_command(commands, translate: Callable[..., str]) -> None:
    _add_record_options(commands.choices["record"], translate)
    care = commands.add_parser("care", help=translate("care.cli.help"))
    care_commands = care.add_subparsers(title=translate("cli.commands"), required=True, metavar="sound-test")
    sound_test = care_commands.add_parser("sound-test", help=translate("care.cli.sound_test.help"))
    sound_test.add_argument("--all", action="store_true", help=translate("care.cli.sound_test.all.help"))
    _add_volume(sound_test, translate)
    sound_test.set_defaults(options_of=lambda args: SoundTestOptions(args.volume, args.all))


def _add_record_options(record, translate: Callable[..., str]) -> None:
    record.add_argument("--no-care", action="store_true", help=translate("care.cli.no_care.help"))
    record.add_argument("--no-sound", action="store_true", help=translate("care.cli.no_sound.help"))
    _add_volume(record, translate)
    record.add_module_options("care", lambda args: CareOptions(not args.no_care, not args.no_sound, args.volume))


def _add_volume(command: argparse.ArgumentParser, translate: Callable[..., str]) -> None:
    command.add_argument("--volume", type=_volume(translate), default=DEFAULT_VOLUME,
                         help=translate("care.cli.volume.help", default=DEFAULT_VOLUME))


def _volume(translate: Callable[..., str]) -> Callable[[str], int]:
    def volume(text: str) -> int:
        if not (text.isascii() and text.isdigit() and int(text) <= 100):
            raise argparse.ArgumentTypeError(translate("care.cli.volume.invalid", value=text))
        return int(text)

    return volume
