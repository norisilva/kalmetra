import functools
import time

import pytest

from kalmetra.care.adapters.command_line import CareOptions
from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.live_alerts import LiveAlerts
from kalmetra.care.adapters.sound.audio_output import SoundLibraryMissing, SoundUnavailable
from kalmetra.care.adapters.sound.sound_alerts import SoundAlerts
from kalmetra.care.application.preference_watch import PreferenceWatch
from kalmetra.care.domain.alerts import Alert, Signal, Topic
from kalmetra.care.domain.preferences import CarePreferences
from kalmetra.games.f1_25.care_signals import F125SignalTranslator
from kalmetra.i18n.translator import load_translator
from tests.care.adapters.sound.fakes import FakeOutput
from tests.games.f1_25.test_care_signals import lap_data, motion, overtake, session, status, telemetry

NO_SOUND = CarePreferences(sound=False)
OFF = CarePreferences(enabled=False)


class FakeStore:
    def __init__(self, saved: CarePreferences) -> None:
        self.saved = saved

    def load(self, wait: float = 2.0) -> CarePreferences:
        return self.saved


class FakeScreen:
    def __init__(self) -> None:
        self.told = []
        self.state = None

    def announce(self, alert) -> None:
        self.told.append(alert)

    def end(self, topic) -> None:
        self.told.append(topic)

    def start(self) -> None:
        pass

    def apply(self, wanted) -> None:
        pass

    def tick(self, playing: bool, enabled: bool) -> None:
        self.state = (playing, enabled)

    def close(self) -> None:
        self.state = "closed"


class Recording:
    """The alerts of a recording that goes on while the preferences change."""

    def __init__(self, monkeypatch, output: FakeOutput, saved: CarePreferences, options: CareOptions,
                 screens: "list[FakeScreen]") -> None:
        monkeypatch.setattr("kalmetra.care.adapters.sound.sounddevice_output.SounddeviceOutput", lambda: output)
        monkeypatch.setattr("kalmetra.care.adapters.live_alerts.PreferenceWatch",
                            functools.partial(PreferenceWatch, every=0.01))
        self.lines: list[str] = []
        self._store = FakeStore(saved)
        console = CareConsole(load_translator("en", ["kalmetra.care.locales"]), self.lines.append)
        outputs = [SoundAlerts(options.over(saved), console)] if options.sound else []
        self.alerts = LiveAlerts(None, self._store, saved, options, console, [*outputs, *screens])

    def until(self, happened) -> None:
        deadline = time.monotonic() + 5
        while not happened():
            assert time.monotonic() < deadline, self.lines
            self.alerts.tick()
            time.sleep(0.005)

    def change(self, saved: CarePreferences) -> str:
        """What is said next."""
        said = len(self.lines)
        self._store.saved = saved
        self.until(lambda: len(self.lines) > said)
        assert len(self.lines) == said + 1
        return self.lines[-1]


@pytest.fixture
def recording(monkeypatch):
    started = []

    def start(output: FakeOutput, saved: CarePreferences = CarePreferences(), options: CareOptions = CareOptions(),
              screens: tuple[FakeScreen, ...] = ()) -> Recording:
        started.append(Recording(monkeypatch, output, saved, options, list(screens)))
        return started[-1]

    yield start
    for each in started:
        each.alerts.close()


@pytest.mark.parametrize("error, told", [(SoundLibraryMissing("no module"), "kalmetra[care]"),
                                         (SoundUnavailable("no device"), "no device")])
def test_sound_turned_on_with_no_output_says_why_nothing_plays(recording, error, told):
    output = FakeOutput(open_errors=[error])
    race = recording(output, NO_SOUND)
    race.until(lambda: not output.open_errors and output.closed)
    assert len(race.lines) == 1
    assert told in race.change(CarePreferences())


def test_sound_turned_on_says_where_it_plays(recording):
    output = FakeOutput()
    race = recording(output, NO_SOUND)
    race.until(lambda: output.idled > 2)
    assert len(race.lines) == 1
    assert "Headset" in race.change(CarePreferences())


def test_what_is_turned_off_while_it_records_is_said(recording):
    race = recording(FakeOutput())
    race.until(lambda: any("Headset" in line for line in race.lines))
    assert "sound off" in race.change(NO_SOUND)
    off = race.change(OFF)
    assert "is off" in off and "open Kalmetra again" not in off
    assert "sound off" in race.change(NO_SOUND)
    assert "Headset" in race.change(CarePreferences())


def test_without_sound_for_this_run_the_dashboard_cannot_turn_it_on(recording):
    output = FakeOutput()
    race = recording(output, NO_SOUND, CareOptions(sound=False), (FakeScreen(),))
    assert "without sound" in race.lines[0]
    assert "is off" in race.change(OFF)
    assert "without sound" in race.change(CarePreferences())
    assert output.opened == 0


def test_the_screen_knows_whether_alerts_are_on_and_when_the_recorder_closes(recording):
    screen = FakeScreen()
    race = recording(FakeOutput(), NO_SOUND, screens=(screen,))
    race.alerts.tick()
    assert screen.state == (False, True)  # on, with no game yet
    race.change(OFF)
    assert screen.state == (False, False)
    race.alerts.close()
    assert screen.state == "closed"


def test_an_output_that_breaks_takes_no_other_with_it_and_is_told_once(recording):
    class Broken(FakeScreen):
        def tick(self, playing: bool, enabled: bool) -> None:
            raise RuntimeError("broken screen")

        def close(self) -> None:
            raise RuntimeError("broken screen")

    screen = FakeScreen()
    race = recording(FakeOutput(), NO_SOUND, screens=(Broken(), screen))
    for _ in range(3):
        race.alerts.tick()
    assert screen.state == (False, True)
    assert len([line for line in race.lines if "broken screen" in line]) == 1
    race.alerts.close()
    assert screen.state == "closed"


def test_a_change_that_keeps_the_alerts_playing_says_nothing(recording):
    race = recording(FakeOutput())
    race.until(lambda: any("Headset" in line for line in race.lines))
    said = list(race.lines)
    race._store.saved = CarePreferences(volume=10)
    for _ in range(20):
        race.alerts.tick()
        time.sleep(0.005)
    assert race.lines == said


class Garage:
    """A game that says the driver sits in the garage."""

    def signals_of(self, received_at: float, packet: bytes) -> list[Signal]:
        return [Signal(Topic.DRIVING, False, received_at)]


def play(saved: CarePreferences, minutes: int) -> tuple[list[str], list[str]]:
    """What the screen and the console are told."""
    now, lines, screen = [0.0], [], FakeScreen()
    console = CareConsole(load_translator("en", ["kalmetra.care.locales"]), lines.append)
    alerts = LiveAlerts(Garage(), FakeStore(saved), saved, CareOptions(), console, [screen], clock=lambda: now[0])
    for second in range(minutes * 60):
        now[0] = float(second)
        alerts.handle(now[0], b"")
        alerts.tick()
    alerts.close()
    return [alert.text_key for alert in screen.told if isinstance(alert, Alert)], lines


def test_after_an_hour_of_playing_it_suggests_a_break_on_the_screen_and_on_the_console():
    shown, lines = play(NO_SOUND, minutes=62)

    assert shown == ["care.alert.break_reminder"]
    assert not [line for line in lines if "failed" in line]
    assert len([line for line in lines if "60 minutes" in line]) == 1


def test_how_long_until_a_break_is_up_to_the_driver():
    assert play(CarePreferences(sound=False, break_every=30), minutes=62)[0] == [
        "care.alert.break_reminder"] * 2


@pytest.mark.parametrize("saved", [OFF, CarePreferences(muted=frozenset({"break_reminder"}))])
def test_no_break_is_suggested_to_who_turned_it_off(saved):
    shown, lines = play(saved, minutes=62)

    assert shown == [] and not [line for line in lines if "60 minutes" in line]


def test_what_the_game_really_tells_never_counts_as_a_failure():
    lines: list[str] = []
    console = CareConsole(load_translator("en", ["kalmetra.care.locales"]), lines.append)
    alerts = LiveAlerts(F125SignalTranslator(), FakeStore(NO_SOUND), NO_SOUND, CareOptions(), console, [FakeScreen()])
    for raw in (session(), session(), session(), lap_data(), telemetry(200), status(), overtake(True), motion()):
        alerts.handle(time.time(), raw)
        alerts.tick()
    alerts.close()

    assert not [line for line in lines if "failed" in line]
