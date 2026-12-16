import argparse
import functools
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn

from kalmetra.domain.settings import DEFAULT_TELEMETRY_PORT as DEFAULT_PORT
from kalmetra.i18n.translator import SUPPORTED_LANGUAGES, Translator

DEFAULT_BIND_ADDRESS = "127.0.0.1"
DEFAULT_API_PORT = 8720  # the data, for programs; the dashboard program listens on its own port
DEFAULT_DASHBOARD_PORT = 8730
START_DASHBOARD_PORT = 8720  # what `kalmetra` opens for the driver: the address the dashboard has always had
START_API_PORT = 8721  # behind it, only for the dashboard program


def default_data_directory() -> Path:
    # Local app data, not Documents: Documents is often synced to the cloud and recordings must stay local.
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / "Kalmetra" / "recordings"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "kalmetra" / "recordings"


def default_settings_file() -> Path:
    return default_data_directory().parent / "settings.json"


@dataclass(frozen=True)
class RecordOptions:
    port: int
    bind_address: str
    data_directory: Path
    game_id: str
    forward_port: int | None = None
    modules: Mapping[str, object] = field(default_factory=dict)  # what each module added to the command


@dataclass(frozen=True)
class RecoverOptions:
    files: list[Path]
    data_directory: Path


@dataclass(frozen=True)
class IndexOptions:
    files: list[Path]
    data_directory: Path


@dataclass(frozen=True)
class ApiOptions:
    port: int
    data_directory: Path
    settings_file: Path
    game_id: str
    allowed_origins: tuple[str, ...] = ()  # the pages of other addresses that may read the live alerts


@dataclass(frozen=True)
class DashboardOptions:
    port: int
    api_port: int


@dataclass(frozen=True)
class UpdateOptions:
    pass


@dataclass(frozen=True)
class StartOptions:
    record: RecordOptions
    api_port: int
    settings_file: Path
    dashboard_port: int = START_DASHBOARD_PORT
    allowed_origins: tuple[str, ...] = ()


def _port_number(translate: Translator):
    def port_number(text: str) -> int:
        if not (text.isascii() and text.isdigit() and 1 <= int(text) <= 65535):
            raise argparse.ArgumentTypeError(translate("cli.port.invalid", value=text))
        return int(text)

    return port_number


_SITE = re.compile(r"(https?)://([a-z0-9._-]+|\[[0-9a-f:.]+\])(?::([0-9]*))?/?")
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _origin(translate: Translator):
    def origin(text: str) -> str:
        site = _SITE.fullmatch(text.lower())
        port = int(site[3] or _DEFAULT_PORTS[site[1]]) if site else 0
        # `null` is refused too: any page that hides its address sends it.
        if site is None or port > 65_535:
            raise argparse.ArgumentTypeError(translate("cli.allow_origin.invalid", value=text))
        # As a browser writes it, without the default port, or it would never match.
        return f"{site[1]}://{site[2]}" + ("" if port == _DEFAULT_PORTS[site[1]] else f":{port}")

    return origin


def requested_language(argv: list[str]) -> str | None:
    early = argparse.ArgumentParser(add_help=False)
    early.add_argument("--lang")
    return early.parse_known_args(argv)[0].lang


class _TranslatedParser(argparse.ArgumentParser):
    def __init__(self, translate: Translator, common: argparse.ArgumentParser, **kwargs) -> None:
        self._translate = translate
        self._common = common
        super().__init__(add_help=False, formatter_class=self._formatter_for(translate), parents=[common], **kwargs)
        self._optionals.title = translate("cli.options")
        self.add_argument("-h", "--help", action="help", help=translate("cli.help.help"))

    def add_subparsers(self, **kwargs):
        return super().add_subparsers(
            parser_class=functools.partial(_TranslatedParser, self._translate, self._common), **kwargs)

    def add_module_options(self, module: str, options_of: Callable[[argparse.Namespace], object]) -> None:
        """What `options_of(args)` gives goes to `RecordOptions.modules[module]`."""
        self.set_defaults(module_options={**(self.get_default("module_options") or {}), module: options_of})

    @staticmethod
    def _formatter_for(translate: Translator) -> type[argparse.HelpFormatter]:
        class TranslatedFormatter(argparse.HelpFormatter):
            def add_usage(self, usage, actions, groups, prefix=None):
                super().add_usage(usage, actions, groups, translate("cli.usage") if prefix is None else prefix)

        return TranslatedFormatter

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(2, self._translate("cli.error", program=self.prog, message=message) + "\n")


def parse_command(
    argv: list[str], translate: Translator, game_ids: Sequence[str],
    module_commands: Sequence[Callable[..., None]] = (),
) -> object:
    """The options of the command asked for.

    A module adds its commands with `add(commands, translate)`, each with an `options_of(args)` default, and its options
    to `commands.choices["record"]`, telling how to read them with its `add_module_options`.
    """
    # Read here only to be checked and listed in every help: requested_language picks it up wherever it is.
    language = argparse.ArgumentParser(add_help=False)
    language.add_argument("--lang", choices=SUPPORTED_LANGUAGES,
                          help=translate("cli.language.help", choices=", ".join(SUPPORTED_LANGUAGES)))
    parser = _TranslatedParser(translate, language, prog="kalmetra", description=translate("cli.description"))
    origins = {"action": "append", "type": _origin(translate), "metavar": "URL",
               "help": translate("cli.allow_origin.help")}
    parser.add_argument("--allow-origin", dest="start_allow_origin", **origins)
    commands = parser.add_subparsers(dest="command", title=translate("cli.commands"))
    record = commands.add_parser("record", help=translate("cli.record.help"))
    data_directory = default_data_directory()
    port_number = _port_number(translate)
    record.add_argument("--port", type=port_number, default=DEFAULT_PORT,
                        help=translate("cli.port.help", default=DEFAULT_PORT))
    record.add_argument("--bind", default=DEFAULT_BIND_ADDRESS,
                        help=translate("cli.bind.help", default=DEFAULT_BIND_ADDRESS))
    record.add_argument("--data-dir", type=Path, default=data_directory,
                        help=translate("cli.data_dir.help", default=data_directory))
    record.add_argument("--game", choices=game_ids, default=game_ids[0],
                        help=translate("cli.game.help", default=game_ids[0]))
    record.add_argument("--forward-port", type=port_number, help=translate("cli.forward_port.help"))
    recover = commands.add_parser("recover", help=translate("cli.recover.help"))
    recover.add_argument("files", nargs="+", type=Path, help=translate("cli.recover.files.help"))
    recover.add_argument("--data-dir", type=Path, default=data_directory,
                         help=translate("cli.data_dir.help", default=data_directory))
    index = commands.add_parser("index", help=translate("cli.index.help"))
    index.add_argument("files", nargs="*", type=Path, help=translate("cli.index.files.help"))
    index.add_argument("--data-dir", type=Path, default=data_directory,
                       help=translate("cli.data_dir.help", default=data_directory))
    api = commands.add_parser("api", help=translate("cli.api.help"))
    api.add_argument("--port", type=port_number, default=DEFAULT_API_PORT,
                     help=translate("cli.api.port.help", default=DEFAULT_API_PORT))
    api.add_argument("--data-dir", type=Path, default=data_directory,
                     help=translate("cli.data_dir.help", default=data_directory))
    api.add_argument("--game", choices=game_ids, default=game_ids[0],
                     help=translate("cli.api.game.help", default=game_ids[0]))
    api.add_argument("--allow-origin", **origins)
    dashboard = commands.add_parser("dashboard", help=translate("cli.dashboard.help"))
    dashboard.add_argument("--port", type=port_number, default=DEFAULT_DASHBOARD_PORT,
                           help=translate("cli.dashboard.port.help", default=DEFAULT_DASHBOARD_PORT))
    dashboard.add_argument("--api-port", type=port_number, default=DEFAULT_API_PORT,
                           help=translate("cli.dashboard.api_port.help", default=DEFAULT_API_PORT))
    commands.add_parser("update", help=translate("cli.update.help"))
    for add_commands in module_commands:
        add_commands(commands, translate)
    args = parser.parse_args(argv)
    if hasattr(args, "options_of"):
        return args.options_of(args)
    if args.command == "record" and args.forward_port == args.port:
        record.error(translate("cli.forward_port.same", port=args.port))
    if args.command is None:
        return StartOptions(RecordOptions(DEFAULT_PORT, DEFAULT_BIND_ADDRESS, data_directory, game_ids[0]),
                            START_API_PORT, default_settings_file(),
                            allowed_origins=tuple(args.start_allow_origin or ()))
    if args.start_allow_origin:
        parser.error(translate("cli.allow_origin.place"))
    if args.command == "recover":
        return RecoverOptions(args.files, args.data_dir)
    if args.command == "index":
        return IndexOptions(args.files, args.data_dir)
    if args.command == "api":
        return ApiOptions(args.port, args.data_dir, default_settings_file(), args.game, tuple(args.allow_origin or ()))
    if args.command == "dashboard":
        return DashboardOptions(args.port, args.api_port)
    if args.command == "update":
        return UpdateOptions()
    modules = {name: options_of(args) for name, options_of in getattr(args, "module_options", {}).items()}
    return RecordOptions(args.port, args.bind, args.data_dir, args.game, args.forward_port, modules)
