"""The recorder with Care, put together as the program does it, with a fake sound output."""
import json
import socket
import sqlite3
import sys
import threading
import time
from contextlib import closing
from pathlib import Path

import pytest

from kalmetra import main as program
from kalmetra.adapters.inbound.cli.arguments import RecordOptions
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.care.adapters.command_line import CareOptions
from kalmetra.care.adapters.live.live_feed import live_port
from kalmetra.care.adapters.preferences.sqlite_preferences import SqlitePreferences
from kalmetra.care.adapters.sound.audio_output import SoundLibraryMissing
from kalmetra.care.adapters.sound.sound_table import SOUNDS
from kalmetra.care.adapters.sound.tones import render
from kalmetra.care.domain.alerts import Side
from kalmetra.care.domain.preferences import CarePreferences
from kalmetra.i18n.translator import load_translator
from tests.care.adapters.live.test_alert_stream import LiveApi
from tests.care.adapters.sound.fakes import FakeOutput
from tests.games.f1_25.packets_2026 import HEADER
from tests.unit.cli.test_record_command import FakeProcess

ENGLISH = load_translator("en", program.LOCALE_PACKAGES)


def lights_out(frame: int) -> bytes:
    return HEADER.pack(2026, 26, 1, 0, 1, 3, 77, 1.0, frame, frame, 7, 255) + b"LGOT" + bytes(12)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def race(tmp_path: Path, monkeypatch, output: FakeOutput, care=CareOptions(), until=lambda lines: False,
         make_sink=None, screen_port: int | None = None) -> tuple[int, list[str]]:
    """Records for real over UDP, sending the start of a race until it is heard or the time is over."""
    monkeypatch.setattr("kalmetra.care.adapters.sound.sounddevice_output.SounddeviceOutput", lambda: output)
    if make_sink is not None:
        monkeypatch.setattr("kalmetra.care.adapters.sound.sound_alert_sink.SoundAlertSink", make_sink)
    port, lines, stop, codes = free_port(), [], threading.Event(), []
    options = RecordOptions(port, "127.0.0.1", tmp_path, "f1_25", modules={"care": care})
    recording = threading.Thread(target=lambda: codes.append(program.record(
        options, ConsoleReporter(ENGLISH, lines.append), lambda arguments: FakeProcess([]), stop,
        program.care_starter(ENGLISH, lines.append, tmp_path / "settings", screen_port or free_port()))))
    recording.start()
    deadline = time.monotonic() + 5
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as game:
        frame = 0
        while time.monotonic() < deadline and not until(lines):
            frame += 1
            game.sendto(lights_out(frame), ("127.0.0.1", port))
            time.sleep(0.02)
    stop.set()
    recording.join(10)
    assert not recording.is_alive()
    return codes[0], lines


def test_the_start_of_a_race_is_heard_while_it_is_recorded(tmp_path, monkeypatch):
    output = FakeOutput()
    expected = render(SOUNDS["lights_out"], Side.BOTH, 40)
    code, lines = race(tmp_path, monkeypatch, output, CareOptions(volume=40), until=lambda _: output.written)
    assert code == 0
    assert output.written[0].startswith(expected)
    said = [next(i for i, line in enumerate(lines) if part in line) for part in ("Listening", "--no-care")]
    assert said == sorted(said)
    assert any("Headset" in line for line in lines)
    assert list(tmp_path.glob("*.f1pcap")), lines


def test_turned_off_for_this_run_it_does_nothing_at_all(tmp_path, monkeypatch):
    output = FakeOutput()
    with live_port(0) as screen:
        screen.settimeout(0.5)
        deadline = time.monotonic() + 0.5
        code, lines = race(tmp_path, monkeypatch, output, CareOptions(enabled=False),
                           until=lambda _: time.monotonic() > deadline, screen_port=screen.getsockname()[1])
        with pytest.raises(TimeoutError):
            screen.recv(65536)
    assert code == 0 and output.opened == 0
    assert not any("Care" in line for line in lines)


def test_without_sound_for_this_run_the_alerts_still_reach_the_screen(tmp_path, monkeypatch):
    output = FakeOutput()
    boards = []
    with live_port(0) as screen:
        screen.setblocking(False)

        def shown(lines):
            try:
                boards.append(json.loads(screen.recv(65536)))
            except BlockingIOError:
                pass
            return any(board.get("alerts") for board in boards)

        code, lines = race(tmp_path, monkeypatch, output, CareOptions(sound=False), until=shown,
                           screen_port=screen.getsockname()[1])
    assert code == 0 and output.opened == 0
    assert boards[-1]["alerts"][0]["alert"] == "lights_out"
    assert len([line for line in lines if "without sound" in line]) == 1
    assert not any("play as short beeps" in line for line in lines)


def test_what_became_of_the_sounds_goes_from_the_recorder_to_the_api(tmp_path, monkeypatch):
    api, told = LiveApi(), []

    def played(lines) -> bool:
        told.append(api.get("/v1/care/alerts/stats")[1])
        return bool(told[-1]["sound"] and told[-1]["sound"]["played"])

    try:
        race(tmp_path, monkeypatch, FakeOutput(), until=played, screen_port=api.boards.getsockname()[1])
    finally:
        api.close()
    assert told[-1]["state"] == "playing" and told[-1]["sound"]["played"] > 0


def test_the_alerts_are_never_sent_to_the_port_of_the_telemetry(tmp_path, monkeypatch):
    port = free_port()
    monkeypatch.setattr(f"{__name__}.free_port", lambda: port)
    sent = []
    monkeypatch.setattr("kalmetra.care.adapters.live.board_sender.BoardSender.__init__",
                        lambda self, *args: sent.append(args))
    output = FakeOutput()
    code, _ = race(tmp_path, monkeypatch, output, until=lambda _: output.written)
    assert code == 0 and output.written and not sent


def test_preferences_saved_while_it_records_apply_without_opening_it_again(tmp_path, monkeypatch):
    output = FakeOutput()
    store = SqlitePreferences(tmp_path / "settings" / "care.db")
    store.save(CarePreferences(volume=40))
    quiet = render(SOUNDS["lights_out"], Side.BOTH, 10)

    def turned_down(lines):
        if output.written and store.load().volume == 40:
            store.save(CarePreferences(volume=10))
        return any(sound.startswith(quiet) for sound in list(output.written))

    race(tmp_path, monkeypatch, output, until=turned_down)
    assert output.written[0].startswith(render(SOUNDS["lights_out"], Side.BOTH, 40))
    assert any(sound.startswith(quiet) for sound in output.written)


def test_turned_off_in_the_dashboard_it_stays_out_of_the_way_and_says_so(tmp_path, monkeypatch):
    SqlitePreferences(tmp_path / "settings" / "care.db").save(CarePreferences(enabled=False))
    output = FakeOutput()
    deadline = time.monotonic() + 0.5
    code, lines = race(tmp_path, monkeypatch, output, until=lambda _: time.monotonic() > deadline)
    assert code == 0 and output.opened == 0
    assert any("is off" in line for line in lines)


def test_with_the_sound_off_it_never_says_that_alerts_play(tmp_path, monkeypatch):
    store = SqlitePreferences(tmp_path / "settings" / "care.db")
    store.save(CarePreferences(sound=False))
    output = FakeOutput()

    def then_turned_on(lines):
        if output.idled > 5 and any("sound off" in line for line in lines):
            assert not any("Headset" in line for line in lines) or store.load().sound
            store.save(CarePreferences())
        return any("Headset" in line for line in lines)

    code, lines = race(tmp_path, monkeypatch, output, until=then_turned_on)
    assert code == 0
    assert not any("play as short beeps" in line for line in lines)
    assert len([line for line in lines if "Headset" in line]) == 1


def test_busy_preferences_never_delay_the_recording(tmp_path, monkeypatch):
    path = tmp_path / "settings" / "care.db"
    SqlitePreferences(path).save(CarePreferences(enabled=False))
    with closing(sqlite3.connect(path, isolation_level=None, check_same_thread=False)) as other:
        other.execute("BEGIN EXCLUSIVE")
        started = time.monotonic()
        code, _ = race(tmp_path, monkeypatch, FakeOutput(),
                       until=lambda lines: any("Listening" in line for line in lines))
        assert time.monotonic() - started < 2.0
    assert code == 0


def test_a_broken_alert_never_costs_the_recording_and_is_told_once(tmp_path, monkeypatch):
    class BrokenSink:
        def __init__(self, player, volume):
            pass

        def announce(self, alert):
            raise RuntimeError("sink bug")

        def end(self, topic):
            pass

    code, lines = race(tmp_path, monkeypatch, FakeOutput(), make_sink=BrokenSink,
                       until=lambda lines: any("sink bug" in line for line in lines))
    assert code == 0
    assert len([line for line in lines if "sink bug" in line]) == 1
    assert list(tmp_path.glob("*.f1pcap"))


def test_care_that_cannot_even_be_loaded_never_keeps_a_race_from_being_recorded(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "kalmetra.care.adapters.live_alerts", None)  # importing it now fails
    code, lines = race(tmp_path, monkeypatch, FakeOutput(),
                       until=lambda lines: any("Recording session" in line for line in lines))
    assert code == 0
    assert list(tmp_path.glob("*.f1pcap"))
    assert len([line for line in lines if "alerts stopped" in line]) == 1


def test_alerts_that_all_stopped_are_not_told_as_one_that_failed(tmp_path, monkeypatch):
    def no_sounds(player, volume):
        raise RuntimeError("cannot make the sounds")

    code, lines = race(tmp_path, monkeypatch, FakeOutput(), make_sink=no_sounds,
                       until=lambda lines: any("cannot make" in line for line in lines))
    assert code == 0
    assert ["alerts stopped" in line for line in lines if "cannot make" in line] == [True]


def test_without_the_sound_library_it_records_and_says_how_to_get_it(tmp_path, monkeypatch):
    output = FakeOutput(open_errors=[SoundLibraryMissing("no module")])
    code, lines = race(tmp_path, monkeypatch, output, until=lambda lines: any("kalmetra[care]" in l for l in lines))
    assert code == 0
    said = [next(i for i, line in enumerate(lines) if part in line) for part in ("--no-care", "kalmetra[care]")]
    assert said == sorted(said)  # first that the alerts are on, then that they have no sound
    assert len([line for line in lines if "kalmetra[care]" in line]) == 1


def test_the_alerts_go_to_the_port_asked_for_and_never_to_where_the_game_or_the_forward_go(tmp_path, monkeypatch):
    sent_to = []
    monkeypatch.setattr("kalmetra.care.adapters.live.board_sender.BoardSender.__init__",
                        lambda self, port, *args, **more: sent_to.append(port))
    monkeypatch.setattr("kalmetra.care.adapters.live.board_sender.BoardSender.start", lambda self: None)
    monkeypatch.setattr("kalmetra.care.adapters.live.board_sender.BoardSender.close", lambda self: None)
    for care, forward in ((CareOptions(screen_port=9001), None), (CareOptions(screen_port=9002), 9002),
                          (CareOptions(), None)):
        options = RecordOptions(7001, "127.0.0.1", tmp_path, "f1_25", forward, {"care": care})
        line = program.care_starter(ENGLISH, lambda text: None, tmp_path / "settings", 7001)(options)
        assert line is not None
        line._build().close()
    assert sent_to == [9001]
