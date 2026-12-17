import contextlib
import functools
import importlib.util
import locale
import os
import socket
import sqlite3
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING

from kalmetra.adapters.inbound.cli.arguments import (
    DEFAULT_API_PORT,
    ApiOptions,
    DashboardOptions,
    IndexOptions,
    RecordOptions,
    RecoverOptions,
    StartOptions,
    UpdateOptions,
    default_settings_file,
    parse_command,
    requested_language,
)
from kalmetra.adapters.inbound.cli.console_output import BackgroundPrinter
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.adapters.inbound.cli.console_window import stop_when_closed
from kalmetra.adapters.inbound.cli.replay_command import ReplayOptions, add_replay_command
from kalmetra.adapters.inbound.udp.packet_feed import UdpPacketFeed
from kalmetra.adapters.outbound.f1pcap.recording_files import (
    EXTENSION,
    DamagedRecording,
    F1pcapRecordingSink,
    F1pcapRecordingSource,
    OpenRecording,
    RecordingInUse,
    UnsupportedRecordingFormat,
    finished_recordings,
    recorded_game,
)
from kalmetra.adapters.outbound.settings.json_file import JsonSettingsFile
from kalmetra.adapters.outbound.sqlite.history_reader import SqliteHistoryReader
from kalmetra.adapters.outbound.sqlite.session_store import (
    DATABASE_FILE_NAME,
    NewerSchema,
    SqliteSessionStore,
    upgrade_history,
)
from kalmetra.adapters.outbound.udp.packet_sender import UdpPacketSender, UnknownTarget
from kalmetra.adapters.process.background_work import BackgroundWork, StartBackground
from kalmetra.adapters.process.low_priority import (
    lower_own_priority,
    restore_own_priority,
    start_low_priority,
    start_normal_priority,
)
from kalmetra.adapters.process.packaged_program import (
    PackagedEnvironment,
    remove_leftover_unpacks,
    unpacked_program,
)
from kalmetra.application.classification import FailSafeClassifier
from kalmetra.application.indexing import index_recordings
from kalmetra.application.ports import GameModule, GameTelemetrySetup, PacketFeed, ReleaseSourceUnavailable
from kalmetra.application.recording_loop import run_recording_loop
from kalmetra.application.replay import EmptyRecording, ReplayProgress, SeekBeyondEnd, run_replay
from kalmetra.application.session_recorder import SessionRecorder
from kalmetra.application.updates import UpdateChecker
from kalmetra.care.adapters.command_line import CareOptions, SoundTestOptions, add_care_command
from kalmetra.domain.recording import RecordedSession, RecordingKey
from kalmetra.domain.settings import GameProfile, Settings
from kalmetra.games.f1_25.care_signals import F125SignalTranslator
from kalmetra.games.f1_25.game import F125Game
from kalmetra.games.f1_25.telemetry_setup import GAME_PROCESS, F125TelemetrySetup
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, Translator, detect_language, load_translator

if TYPE_CHECKING:
    from kalmetra.care.adapters.preferences.sqlite_preferences import SqlitePreferences
    from kalmetra.care.application.care_line import CareLine
    from fastapi import FastAPI


@dataclass(frozen=True)
class GamePlugin:
    build: Callable[[], GameModule]
    locale_catalog: str
    default_port: int
    telemetry_setup: Callable[[], GameTelemetrySetup] | None = None  # a game whose settings Kalmetra can set


def _f1_25_telemetry_setup() -> GameTelemetrySetup:
    from kalmetra.adapters.process.system import documents_folder, process_running

    return F125TelemetrySetup.in_documents(documents_folder(), lambda: process_running(GAME_PROCESS))


GAMES = {"f1_25": GamePlugin(F125Game, "kalmetra.games.f1_25.locales", 20777, _f1_25_telemetry_setup)}
CARE_TRANSLATORS = {"f1_25": F125SignalTranslator}  # the games whose packets Kalmetra Care understands
LOCALE_PACKAGES = (CORE_CATALOG, "kalmetra.care.locales", *(game.locale_catalog for game in GAMES.values()))
# What a page of an address the user allows may read: never the history or the settings.
SHARED_PATHS = ("/v1/care/alerts", "/v1/care/signals", "/v1/locales")
RELEASES_REPOSITORY = "norisilva/kalmetra"
OPTIONAL_PARTS = {"dashboard": "kalmetra_dashboard", "care": "sounddevice"}  # each extra, and the module it brings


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


class _IndexAfterSave:
    def __init__(self, reporter: ConsoleReporter, background: BackgroundWork, data_directory: Path) -> None:
        self._reporter = reporter
        self._background = background
        self._data_directory = data_directory

    def recording_started(self, key: RecordingKey) -> None:
        self._reporter.recording_started(key)

    def recording_saved(self, session: RecordedSession) -> None:
        self._reporter.recording_saved(session)
        self._background.run(["index", "--data-dir", str(self._data_directory), session.location])


def record(options: RecordOptions, reporter: ConsoleReporter, start_background: StartBackground,
           stop: threading.Event | None = None,
           care_of: "Callable[[RecordOptions], CareLine | None]" = lambda options: None) -> int:
    stop = stop or threading.Event()
    care = care_of(options)
    try:
        feed = UdpPacketFeed(options.port, options.bind_address, forward_port=options.forward_port,
                            tap=None if care is None else care.offer)
    except OSError as error:
        reporter.port_unavailable(options.port, error)
        return 1

    sink = F1pcapRecordingSink(options.data_directory)
    leftovers = sink.interrupted_recordings()
    background = BackgroundWork(start_background)
    listener = _IndexAfterSave(reporter, background, options.data_directory)
    recorder = SessionRecorder(GAMES[options.game_id].build(), sink, listener)
    data_directory = ["--data-dir", str(options.data_directory)]

    feed.start()
    loop, failures = start_recording_thread(feed, recorder)
    reporter.listening(feed.port, options.data_directory)
    if options.forward_port is not None:
        reporter.forwarding(options.forward_port)
    if care is not None:
        care.start()
    try:
        # Started once recording runs, at idle priority: recovery and indexing give way to the race.
        if leftovers:
            background.run(["recover", *data_directory, *map(str, leftovers)])
        else:
            background.run(["index", *data_directory])
        while loop.is_alive() and not stop.wait(0.25):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        feed.close()
        background.stop_all()  # sessions saved on the way out are indexed on the next start
        loop.join()
        if care is not None:
            care.close()  # last: the recording is already safe
    reporter.stopped(feed.received, feed.dropped, recorder.ignored_packets, feed.receive_errors)
    if options.forward_port is not None and feed.forward_errors:
        reporter.not_forwarded(feed.forward_errors, options.forward_port)
    if failures:
        reporter.failed(failures[0])
        return 1
    return 0


def start(options: StartOptions, reporter: ConsoleReporter, start_background: StartBackground,
          open_dashboard: Callable[[str], None], wait_to_close: Callable[[], object], *,
          settings: Settings, game_setup: Callable[[], GameTelemetrySetup] | None,
          stop: threading.Event | None = None,
          care_of: "Callable[[RecordOptions], CareLine | None]" = lambda options: None,
          start_page: StartBackground | None = None, dashboard_installed: bool = True) -> int:
    """`start_page` starts the dashboard program: it only passes things on, so it needs no idle priority."""
    if settings.configure_game and game_setup is not None:
        _set_game_telemetry(game_setup, settings.telemetry_port, reporter)
    recording = replace(options.record, port=settings.telemetry_port, forward_port=settings.forward_port)
    if (taken := _why_taken(options.api_port)) is not None:
        # The dashboard would hand what the page asks, such as the settings it saves, to whatever answers there;
        # the race is recorded all the same.
        reporter.dashboard_skipped(options.api_port, taken)
        return record(recording, reporter, start_background, stop, care_of)
    launched: list = []
    failure: Exception | None = None
    try:
        launched.append(start_background(["api", "--port", str(options.api_port), "--data-dir",
                                          str(options.record.data_directory), "--game", options.record.game_id,
                                          *(part for origin in options.allowed_origins
                                            for part in ("--allow-origin", origin))]))
        if dashboard_installed:
            launched.append((start_page or start_background)(["dashboard", "--port", str(options.dashboard_port),
                                                              "--api-port", str(options.api_port)]))
            url = f"http://127.0.0.1:{options.dashboard_port}/"
            reporter.dashboard_address(url)
            open_dashboard(url)
        else:
            reporter.started_without_dashboard()
        code = record(recording, reporter, start_background, stop, care_of)
    except Exception as error:
        code, failure = 1, error
    finally:
        for process in reversed(launched):
            process.terminate()
        for process in reversed(launched):
            process.wait()
    if failure is not None:
        reporter.start_failed(failure)
    if code != 0:
        reporter.press_enter_to_close()  # opened with a double click, the window would close before it is read
        wait_to_close()
    return code


def _why_taken(port: int) -> OSError | None:
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as error:
            return error
    return None


def _settings_file(path: Path, game: GamePlugin) -> JsonSettingsFile:
    return JsonSettingsFile(path, defaults=Settings(telemetry_port=game.default_port))


def _set_game_telemetry(game_setup: Callable[[], GameTelemetrySetup], port: int, reporter: ConsoleReporter) -> None:
    try:
        reporter.game_setup(game_setup().configure(port), port)
    except Exception as error:
        reporter.game_setup_failed(error)  # nothing in setting the game may keep the race from being recorded


def recover(options: RecoverOptions, reporter: ConsoleReporter,
            lower_priority: Callable[[], None] = lower_own_priority) -> int:
    try:
        _set_priority(lower_priority)
        recovered = [_recover_one(leftover, reporter) for leftover in options.files]
        indexed = _index_all(IndexOptions([], options.data_directory), reporter)
    except KeyboardInterrupt:
        return 130
    return 0 if all(recovered) and indexed else 1


def index(options: IndexOptions, reporter: ConsoleReporter,
          lower_priority: Callable[[], None] = lower_own_priority) -> int:
    try:
        _set_priority(lower_priority)
        return 0 if _index_all(options, reporter) else 1
    except KeyboardInterrupt:
        return 130


def api(options: ApiOptions, reporter: ConsoleReporter, translate: Translator, language: str,
        lower_priority: Callable[[], None] = lower_own_priority,
        normal_priority: Callable[[], None] = restore_own_priority,
        serve: "Callable[[FastAPI, socket.socket], None] | None" = None) -> int:
    # Imported here: FastAPI and pydantic would add their load time and memory to the recorder, which never serves.
    from kalmetra.adapters.inbound.http_api import server
    from kalmetra.adapters.inbound.http_api.app import SharedReading, create_app
    from kalmetra.adapters.process.system import DesktopFolder
    from kalmetra.care.adapters.http_api import care_router
    from kalmetra.care.adapters.live.live_care_api import LiveCareApi

    # The file manager would pass them on to a Kalmetra.exe opened from it, which would reuse this run's files.
    PackagedEnvironment.take_from(os.environ)
    try:
        listener = server.local_listener(options.port)
    except OSError as error:
        reporter.port_unavailable(options.port, error)
        return 1
    game = GAMES[options.game_id]
    settings = _settings_file(options.settings_file, game)
    port = listener.getsockname()[1]
    boards = _care_board_port(port, settings.load().telemetry_port, translate)
    with listener, boards or contextlib.nullcontext():
        _set_priority(lower_priority)  # the API answers with the time the game leaves idle
        # Except while somebody follows the alerts or the signals: at idle priority they would come late.
        live = LiveCareApi(boards, lambda watched: _set_priority(normal_priority if watched else lower_priority))
        database = options.data_directory / DATABASE_FILE_NAME
        _upgrade_history(database, reporter)
        history = SqliteHistoryReader(database)
        app = create_app(history, translate, version("kalmetra"), LocaleCatalogs(LOCALE_PACKAGES, language),
                         update_checker(), settings,
                         GameProfile(options.game_id, game.default_port, game.telemetry_setup is not None),
                         DesktopFolder(options.data_directory),
                         {"care": lambda refuse: care_router(care_preferences(options.settings_file.parent), refuse,
                                                             live)},
                         SharedReading(frozenset(options.allowed_origins), SHARED_PATHS))
        reporter.api_listening(port)
        (serve or server.serve)(app, listener)
    return 0


def dashboard(options: DashboardOptions, reporter: ConsoleReporter) -> int:
    # Imported here: the dashboard is a program of its own, which the recorder never loads and may not be installed.
    try:
        from kalmetra_dashboard.server import DashboardServer, built_site
    except ImportError:
        reporter.dashboard_not_installed()
        return 1

    try:
        server = DashboardServer(options.port, options.api_port, built_site())
    except OSError as error:
        reporter.port_unavailable(options.port, error)
        return 1
    with server:
        reporter.dashboard_listening(options.port, options.api_port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def replay(options: ReplayOptions, reporter: ConsoleReporter, run_engine: Callable[..., None] = run_replay) -> int:
    recording = options.recording
    if not recording.is_file():
        reporter.file_missing(recording)
        return 1
    if recording.suffix != EXTENSION:  # on Windows, reading a recording in progress keeps it from being saved
        reporter.replay_unfinished(recording)
        return 1
    try:
        sender = UdpPacketSender(options.targets)
    except UnknownTarget as error:
        reporter.replay_unknown_target(error.host, error.reason)
        return 1
    except KeyboardInterrupt:
        return 0  # a name can take long to be found
    with sender:
        reporter.replaying(recording, [f"{host}:{port}" for host, port in options.targets])
        if sender.outside_targets:
            reporter.replaying_outside(sender.outside_targets)
        progress = ReplayProgress()
        try:
            with OpenRecording(recording) as opened:
                run_engine(opened.packets, sender, options.plan, progress)
            code = 1 if sender.failures else 0
            reporter.replay_finished(sender.sent, progress)
        except KeyboardInterrupt:
            code = 0
            reporter.replay_stopped(sender.sent, progress)
        except SeekBeyondEnd as error:
            code = 1
            reporter.replay_seek_beyond_end(options.plan.seek, error.duration)
        except EmptyRecording:
            code = 1
            reporter.replay_empty(recording)
        except DamagedRecording:
            code = 1
            reporter.replay_damaged(recording, sender.sent)
        except UnsupportedRecordingFormat:
            code = 1
            reporter.replay_not_a_recording(recording)
        except (OSError, ValueError, OverflowError) as error:
            code = 1
            reporter.replay_failed(recording, error)
    for target, count in sender.failures.items():
        reporter.replay_not_sent(count, target, sender.last_errors[target])
    return code


def update(reporter: ConsoleReporter, checker: UpdateChecker) -> int:
    try:
        check = checker.check()
    except ReleaseSourceUnavailable as error:
        reporter.update_unavailable(error)
        return 1
    if check.newer:
        reporter.update_available(check)
    else:
        reporter.update_not_needed(check.current)
    return 0


def care_preferences(directory: Path) -> "SqlitePreferences":
    from kalmetra.care.adapters.preferences.sqlite_preferences import DATABASE_FILE_NAME, SqlitePreferences

    return SqlitePreferences(directory / DATABASE_FILE_NAME)


def _care_board_port(port: int, telemetry_port: int, translate: Translator) -> socket.socket | None:
    from kalmetra.care.adapters.console import CareConsole
    from kalmetra.care.adapters.live.live_feed import live_port

    try:
        if port != telemetry_port:  # Windows would give this program the game's packets instead of the recorder
            return live_port(port)
    except OSError:
        pass
    CareConsole(translate, functools.partial(print, flush=True)).screen_unavailable(port)
    return None


def care_starter(translate: Translator, emit: Callable[[str], object], preferences_directory: Path,
                 default_screen_port: int) -> "Callable[[RecordOptions], CareLine | None]":
    """Makes the line of the alerts for a recording, or none when they are off or the game has none."""
    def care_of(options: RecordOptions) -> "CareLine | None":
        care = options.modules.get("care", CareOptions())
        if not care.enabled or options.game_id not in CARE_TRANSLATORS:
            return None
        try:
            from kalmetra.care.adapters.console import CareConsole
            from kalmetra.care.adapters.live_alerts import live_alerts
            from kalmetra.care.application.care_line import CareLine
            from kalmetra.care.application.ports import PreferencesUnavailable
            from kalmetra.care.application.profiles import FACTORY

            console = CareConsole(translate, emit)
            store = care_preferences(preferences_directory)
            try:
                saved = store.load(wait=0.0) or FACTORY  # the game may already be sending
            except PreferencesUnavailable:
                saved = FACTORY  # read again a second later
            if not saved.enabled:
                console.alerts_off()
                return None
            port = care.screen_port or default_screen_port
            if port in (options.port, options.forward_port):  # the alerts would come back as packets of the game
                port = None
            return CareLine(lambda: live_alerts(CARE_TRANSLATORS[options.game_id](), store, saved, care, console, port),
                            console.alerts_stopped)
        except Exception as error:
            emit(translate("care.console.alerts_stopped", error=error))  # the race is recorded all the same
            return None

    return care_of


def care_sound_test(options: SoundTestOptions, translate: Translator) -> int:
    # Imported here: only this command plays sound.
    from kalmetra.care.adapters.sound.sound_test import run_sound_test
    from kalmetra.care.adapters.sound.sounddevice_output import SounddeviceOutput

    return run_sound_test(SounddeviceOutput(), translate, functools.partial(print, flush=True),
                          options.volume, options.every_sound)


def update_checker() -> UpdateChecker:
    # Imported here: urllib.request and http.client would add their load time to every start of the recorder.
    from kalmetra.adapters.outbound.github.releases import GitHubReleases

    current = version("kalmetra")
    return UpdateChecker(current, GitHubReleases(RELEASES_REPOSITORY, f"kalmetra/{current}"), upgrade_command())


def upgrade_command() -> str | None:
    if getattr(sys, "frozen", False):
        return None
    installed = ",".join(part for part, module in OPTIONAL_PARTS.items() if importlib.util.find_spec(module) is not None)
    return "python -m pip install --upgrade " + (f'"kalmetra[{installed}]"' if installed else "kalmetra")


def _upgrade_history(database: Path, reporter: ConsoleReporter) -> None:
    # The reader opens read-only, so an older history is migrated here before anyone reads it.
    if not database.exists():
        return
    try:
        upgrade_history(database)
    except NewerSchema:
        reporter.history_newer()
    except sqlite3.Error as error:
        reporter.history_upgrade_failed(str(database), error)


def _set_priority(change: Callable[[], None]) -> None:
    try:
        change()
    except OSError:
        pass  # started by the recorder, the process is already in the idle class


def _recover_one(leftover: Path, reporter: ConsoleReporter) -> bool:
    if not leftover.is_file():
        reporter.file_missing(leftover)
        return False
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


def _index_all(options: IndexOptions, reporter: ConsoleReporter) -> bool:
    directory = options.data_directory
    directory.mkdir(parents=True, exist_ok=True)
    database = directory / DATABASE_FILE_NAME
    try:
        store = SqliteSessionStore(database, directory)
    except NewerSchema:
        reporter.history_newer()
        return False
    except sqlite3.Error as error:
        reporter.index_failed(str(database), error)
        return False
    missing = [path for path in options.files if not path.is_file()]
    for path in missing:
        reporter.file_missing(path)
    with store:
        recordings = [str(path) for path in options.files or finished_recordings(directory) if path not in missing]
        return index_recordings(recordings, _game_of, F1pcapRecordingSource(), store, reporter) and not missing


def _game_of(location: str) -> GameModule | None:
    game_id = recorded_game(Path(location), GAMES)
    return None if game_id is None else GAMES[game_id].build()


def main(argv: list[str] | None = None) -> int:
    _write_utf8()
    argv = sys.argv[1:] if argv is None else argv
    language = detect_language(requested_language(argv), os.environ.get("KALMETRA_LANG"), locale.getlocale()[0])
    translate = load_translator(language, LOCALE_PACKAGES)
    options = parse_command(argv, translate, list(GAMES), [add_replay_command, add_care_command])
    if isinstance(options, (RecordOptions, StartOptions)):
        return _record_with_window(options, translate, language)
    if isinstance(options, SoundTestOptions):
        return care_sound_test(options, translate)
    reporter = ConsoleReporter(translate, functools.partial(print, flush=True))
    if isinstance(options, RecoverOptions):
        return recover(options, reporter)
    if isinstance(options, IndexOptions):
        return index(options, reporter)
    if isinstance(options, ApiOptions):
        return api(options, reporter, translate, language)
    if isinstance(options, DashboardOptions):
        return dashboard(options, reporter)
    if isinstance(options, ReplayOptions):
        return replay(options, reporter)
    return update(reporter, update_checker())


def _write_utf8() -> None:
    # Before Python 3.15, Windows writes to a file or another program in its legacy code page.
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def _record_with_window(options: RecordOptions | StartOptions, translate: Translator, language: str) -> int:
    unpacked = unpacked_program()
    if unpacked is not None:
        remove_leftover_unpacks(unpacked)
    printer = BackgroundPrinter()
    reporter = ConsoleReporter(translate, printer)
    packaged = PackagedEnvironment.take_from(os.environ)
    start_background = functools.partial(_start_kalmetra, language, packaged)
    # Beside the settings, not the recordings: the dashboard and the recorder must find the same file.
    settings_file = options.settings_file if isinstance(options, StartOptions) else default_settings_file()
    dashboard_installed = importlib.util.find_spec("kalmetra_dashboard") is not None
    if isinstance(options, StartOptions) and not dashboard_installed:
        options = replace(options, api_port=options.dashboard_port)  # the API takes the usual address
    api_port = options.api_port if isinstance(options, StartOptions) else DEFAULT_API_PORT
    care_of = care_starter(translate, printer, settings_file.parent, api_port)
    stop, finished = threading.Event(), threading.Event()
    stop_when_closed(stop, finished)
    try:
        if isinstance(options, StartOptions):
            # Imported here: urllib.request would add its load time to the plain recorder, which opens no page.
            from kalmetra.adapters.process.browser import open_in_background

            game = GAMES[options.record.game_id]
            return start(options, reporter, start_background,
                         lambda url: open_in_background(options.dashboard_port, url, reporter.dashboard_unavailable),
                         functools.partial(_wait_for_enter, printer, finished),
                         settings=_settings_file(options.settings_file, game).load(),
                         game_setup=game.telemetry_setup, stop=stop, care_of=care_of,
                         start_page=functools.partial(_start_normal, language, packaged),
                         dashboard_installed=dashboard_installed)
        return record(options, reporter, start_background, stop, care_of)
    finally:
        finished.set()  # before the last lines: Windows gives a closed window only about 5 s
        printer.flush(timeout=1.0)


def _start_kalmetra(language: str, packaged: PackagedEnvironment, arguments: list[str]):
    return start_low_priority(["--lang", language, *arguments], packaged.for_helpers(os.environ))


def _start_normal(language: str, packaged: PackagedEnvironment, arguments: list[str]):
    return start_normal_priority(["--lang", language, *arguments], packaged.for_helpers(os.environ))


def _wait_for_enter(printer: BackgroundPrinter, finished: threading.Event) -> None:
    finished.set()  # nothing left to save: closing the window now needs no wait
    printer.flush(timeout=1.0)
    try:
        input()
    except EOFError:
        pass
