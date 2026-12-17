import argparse
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kalmetra.application.replay import ReplayPlan
from kalmetra.domain.settings import DEFAULT_TELEMETRY_PORT
from kalmetra.i18n.translator import Translator

DEFAULT_TARGETS = (("127.0.0.1", DEFAULT_TELEMETRY_PORT),)
DEFAULT_PLAN = ReplayPlan()
_AS_FAST_AS_POSSIBLE = "max"


@dataclass(frozen=True)
class ReplayOptions:
    recording: Path
    targets: tuple[tuple[str, int], ...]
    plan: ReplayPlan


def add_replay_command(commands, translate: Translator) -> None:
    replay = commands.add_parser("replay", help=translate("cli.replay.help"))
    replay.add_argument("recording", type=Path, help=translate("cli.replay.recording.help"))
    host, port = DEFAULT_TARGETS[0]
    replay.add_argument("--target", action="append", type=_target(translate), metavar="HOST:PORT",
                        help=translate("cli.replay.target.help", default=f"{host}:{port}"))
    replay.add_argument("--rate", type=_rate(translate), default=DEFAULT_PLAN.rate,
                        help=translate("cli.replay.rate.help", default=DEFAULT_PLAN.rate))
    replay.add_argument("--loop", action="store_true", help=translate("cli.replay.loop.help"))
    seconds = _seconds(translate)
    replay.add_argument("--seek", type=seconds, default=DEFAULT_PLAN.seek, metavar="SECONDS",
                        help=translate("cli.replay.seek.help"))
    replay.add_argument("--max-pause", type=seconds, default=DEFAULT_PLAN.max_pause, metavar="SECONDS",
                        help=translate("cli.replay.max_pause.help", default=DEFAULT_PLAN.max_pause))
    replay.set_defaults(options_of=lambda args: ReplayOptions(
        args.recording, tuple(args.target or DEFAULT_TARGETS),
        ReplayPlan(args.rate, args.seek, args.max_pause, args.loop)))


def _target(translate: Translator) -> Callable[[str], tuple[str, int]]:
    def target(text: str) -> tuple[str, int]:
        host, _, port = text.rpartition(":")
        # 0.0.0.0 is an address to listen on: nothing can be sent to it on Windows.
        if not (host.strip() and host != "0.0.0.0" and ":" not in host
                and port.isascii() and port.isdigit() and 1 <= int(port) <= 65535):
            raise argparse.ArgumentTypeError(translate("cli.replay.target.invalid", value=text))
        return host, int(port)

    return target


def _rate(translate: Translator) -> Callable[[str], float | None]:
    def rate(text: str) -> float | None:
        if text.lower() == _AS_FAST_AS_POSSIBLE:
            return None
        value = _finite(text)
        if value is None or value <= 0:
            raise argparse.ArgumentTypeError(translate("cli.replay.rate.invalid", value=text))
        return value

    return rate


def _seconds(translate: Translator) -> Callable[[str], float]:
    def seconds(text: str) -> float:
        value = _finite(text)
        if value is None or value < 0:
            raise argparse.ArgumentTypeError(translate("cli.replay.seconds.invalid", value=text))
        return value

    return seconds


def _finite(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None
