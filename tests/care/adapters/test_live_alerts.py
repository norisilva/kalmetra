import functools
import time

import pytest

from kalmetra.care.adapters.command_line import CareOptions
from kalmetra.care.adapters.console import CareConsole
from kalmetra.care.adapters.live_alerts import LiveAlerts
from kalmetra.care.adapters.sound.audio_output import SoundLibraryMissing, SoundUnavailable
from kalmetra.care.application.preference_watch import PreferenceWatch
from kalmetra.care.domain.preferences import CarePreferences
from kalmetra.i18n.translator import load_translator
from tests.care.adapters.sound.fakes import FakeOutput

NO_SOUND = CarePreferences(sound=False)
OFF = CarePreferences(enabled=False)


class FakeStore:
    def __init__(self, saved: CarePreferences) -> None:
        self.saved = saved

    def load(self, wait: float = 2.0) -> CarePreferences:
        return self.saved


class Recording:
    """The alerts of a recording that goes on while the preferences change."""

    def __init__(self, monkeypatch, output: FakeOutput, saved: CarePreferences) -> None:
        monkeypatch.setattr("kalmetra.care.adapters.sound.sounddevice_output.SounddeviceOutput", lambda: output)
        monkeypatch.setattr("kalmetra.care.adapters.live_alerts.PreferenceWatch",
                            functools.partial(PreferenceWatch, every=0.01))
        self.lines: list[str] = []
        self._store = FakeStore(saved)
        console = CareConsole(load_translator("en", ["kalmetra.care.locales"]), self.lines.append)
        self.alerts = LiveAlerts(None, self._store, saved, CareOptions().over, console)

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

    def start(output: FakeOutput, saved: CarePreferences = CarePreferences()) -> Recording:
        started.append(Recording(monkeypatch, output, saved))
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


def test_a_change_that_keeps_the_alerts_playing_says_nothing(recording):
    race = recording(FakeOutput())
    race.until(lambda: any("Headset" in line for line in race.lines))
    said = list(race.lines)
    race._store.saved = CarePreferences(volume=10)
    for _ in range(20):
        race.alerts.tick()
        time.sleep(0.005)
    assert race.lines == said
