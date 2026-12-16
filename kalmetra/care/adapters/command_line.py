import argparse
from collections.abc import Callable
from dataclasses import dataclass

DEFAULT_VOLUME = 70


@dataclass(frozen=True)
class SoundTestOptions:
    volume: int
    every_sound: bool


def add_care_command(commands, translate: Callable[..., str]) -> None:
    care = commands.add_parser("care", help=translate("care.cli.help"))
    care_commands = care.add_subparsers(title=translate("cli.commands"), required=True, metavar="sound-test")
    sound_test = care_commands.add_parser("sound-test", help=translate("care.cli.sound_test.help"))
    sound_test.add_argument("--all", action="store_true", help=translate("care.cli.sound_test.all.help"))
    sound_test.add_argument("--volume", type=_volume(translate), default=DEFAULT_VOLUME,
                            help=translate("care.cli.volume.help", default=DEFAULT_VOLUME))
    sound_test.set_defaults(options_of=lambda args: SoundTestOptions(args.volume, args.all))


def _volume(translate: Callable[..., str]) -> Callable[[str], int]:
    def volume(text: str) -> int:
        if not (text.isascii() and text.isdigit() and int(text) <= 100):
            raise argparse.ArgumentTypeError(translate("care.cli.volume.invalid", value=text))
        return int(text)

    return volume
