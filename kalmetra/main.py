import functools
import locale
import os
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kalmetra.adapters.inbound.cli.arguments import RecordOptions, RecoverOptions, parse_command, requested_language
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.adapters.inbound.udp.packet_feed import UdpPacketFeed
from kalmetra.adapters.outbound.f1pcap.recording_files import F1pcapRecordingSink, RecordingInUse, recorded_game
from kalmetra.adapters.process.low_priority import lower_own_priority, start_low_priority
from kalmetra.application.classification import FailSafeClassifier
from kalmetra.application.ports import GameModule, PacketFeed
from kalmetra.application.recording_loop import run_recording_loop
from kalmetra.application.session_recorder import SessionRecorder
from kalmetra.games.f1_25.game import F125Game
from kalmetra.i18n.translator import CORE_CATALOG, detect_language, load_translator


@dataclass(frozen=True)
class GamePlugin:
    build: Callable[[], GameModule]
    locale_catalog: str


GAMES = {"f1_25": GamePlugin(F125Game, "kalmetra.games.f1_25.locales")}
LOCALE_PACKAGES = (CORE_CATALOG, *(game.locale_catalog for game in GAMES.values()))


def start_recording_thread(feed: PacketFeed, recorder: SessionRecorder) -> tuple[threading.Thread, list[BaseException]]:
    failures: list[BaseException] = []

    def run() -> None:
        try:
            run_recording_loop(feed, recorder)
        except BaseException as error:
            failures.append(error)

    thread = threading.Thread(target=run, name="kalmetra-recorder")
    thread.start()
    return thread, failures


def record(options: RecordOptions, reporter: ConsoleReporter,
           start_recovery: Callable[[list[Path]], subprocess.Popen]) -> int:
    try:
        feed = UdpPacketFeed(options.port, options.bind_address)
    except OSError as error:
        reporter.port_unavailable(options.port, error)
        return 1

    sink = F1pcapRecordingSink(options.data_directory)
    leftovers = sink.interrupted_recordings()
    recorder = SessionRecorder(GAMES[options.game_id].build(), sink, reporter)

    feed.start()
    loop, failures = start_recording_thread(feed, recorder)
    reporter.listening(feed.port, options.data_directory)
    recovery = None
    try:
        if leftovers:
            # Separate idle-priority process, started once recording runs: recovery gives way to the race.
            recovery = start_recovery(leftovers)
        while loop.is_alive():
            loop.join(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        feed.close()
        loop.join()
        if recovery is not None:
            recovery.terminate()  # safe: an unfinished recovery is redone from the untouched original
            recovery.wait()
    reporter.stopped(feed.received, feed.dropped, recorder.ignored_packets, feed.receive_errors)
    if failures:
        reporter.failed(failures[0])
        return 1
    return 0


def recover(options: RecoverOptions, reporter: ConsoleReporter,
            lower_priority: Callable[[], None] = lower_own_priority) -> int:
    try:
        try:
            lower_priority()
        except OSError:
            pass  # started by the recorder, the process is already in the idle class
        failed = [leftover for leftover in options.files if not _recover_one(leftover, reporter)]
    except KeyboardInterrupt:
        return 130
    return 1 if failed else 0


def _recover_one(leftover: Path, reporter: ConsoleReporter) -> bool:
    game_id = recorded_game(leftover, GAMES)
    classifier = None if game_id is None else FailSafeClassifier(GAMES[game_id].build().new_classifier(), leftover.name)
    try:
        recovered = F1pcapRecordingSink(leftover.parent).recover(leftover, game_id, classifier)
    except RecordingInUse:
        reporter.recovery_in_use(leftover)
        return True
    except Exception as error:
        reporter.recovery_failed(leftover, error)
        return False
    if recovered is not None:
        reporter.recovered(recovered)
    return True


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    language = detect_language(requested_language(argv), os.environ.get("KALMETRA_LANG"), locale.getlocale()[0])
    translate = load_translator(language, LOCALE_PACKAGES)
    options = parse_command(argv, translate, list(GAMES))
    reporter = ConsoleReporter(translate, functools.partial(print, flush=True))
    if isinstance(options, RecoverOptions):
        return recover(options, reporter)
    return record(options, reporter,
                  lambda leftovers: start_low_priority(["--lang", language, "recover", *map(str, leftovers)]))
