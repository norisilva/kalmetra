import argparse
from collections.abc import Callable
from dataclasses import dataclass, replace

from kalmetra.care.domain.preferences import DEFAULT_VOLUME, CarePreferences


@dataclass(frozen=True)
class CareOptions:
    """Asked for one run. What is left out is as saved in the dashboard."""

    enabled: bool = True
    sound: bool = True
    volume: int | None = None
    screen_port: int | None = None  # where the API listens for the alerts; None is the one of the dashboard

    def over(self, saved: CarePreferences) -> CarePreferences:
        return replace(saved, sound=saved.sound and self.sound,
                       volume=saved.volume if self.volume is None else self.volume)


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
    sound_test.add_argument("--volume", type=_volume(translate), default=DEFAULT_VOLUME,
                            help=translate("care.cli.volume.help", default=DEFAULT_VOLUME))
    sound_test.set_defaults(options_of=lambda args: SoundTestOptions(args.volume, args.all))


def _add_record_options(record, translate: Callable[..., str]) -> None:
    record.add_argument("--no-care", action="store_true", help=translate("care.cli.no_care.help"))
    record.add_argument("--no-sound", action="store_true", help=translate("care.cli.no_sound.help"))
    record.add_argument("--volume", type=_volume(translate), help=translate("care.cli.volume_once.help"))
    record.add_argument("--screen-port", type=_port(translate), help=translate("care.cli.screen_port.help"))
    record.add_module_options("care", lambda args: CareOptions(not args.no_care, not args.no_sound, args.volume,
                                                               args.screen_port))


def _port(translate: Callable[..., str]) -> Callable[[str], int]:
    def port(text: str) -> int:
        if not (text.isascii() and text.isdigit() and 1 <= int(text) <= 65535):
            raise argparse.ArgumentTypeError(translate("cli.port.invalid", value=text))
        return int(text)

    return port


def _volume(translate: Callable[..., str]) -> Callable[[str], int]:
    def volume(text: str) -> int:
        if not (text.isascii() and text.isdigit() and int(text) <= 100):
            raise argparse.ArgumentTypeError(translate("care.cli.volume.invalid", value=text))
        return int(text)

    return volume
