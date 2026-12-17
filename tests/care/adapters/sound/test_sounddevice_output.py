import atexit
import builtins
import sys
from types import SimpleNamespace

import pytest

from kalmetra.care.adapters.sound.audio_output import OutputChanged, SoundLibraryMissing, SoundUnavailable
from kalmetra.care.adapters.sound.sounddevice_output import SounddeviceOutput


class PortAudioError(Exception):
    pass


class FakeSounddevice:
    """The few calls of the library the output makes, with the devices of a Windows computer."""

    PortAudioError = PortAudioError

    def __init__(self, hostapis=({"name": "MME", "default_output_device": 1},
                                 {"name": "Windows WASAPI", "default_output_device": 4})) -> None:
        self.hostapis = hostapis
        self.streams: list[SimpleNamespace] = []
        self.initialized = True
        self.initialize_errors: list[PortAudioError] = []
        self.starts = 1
        self.latency = 0.023
        self.fails_to_open = False
        self.default = SimpleNamespace(device=[0, 1])

    def query_hostapis(self):
        return self.hostapis

    def query_devices(self, device=None, kind=None):
        return {"name": f"device {device}"}

    def WasapiSettings(self, auto_convert):
        return ("wasapi", auto_convert)

    def RawOutputStream(self, **options):
        if self.fails_to_open:
            raise PortAudioError("no device")
        stream = SimpleNamespace(options=options, latency=self.latency, written=[], calls=[], device=options["device"],
                                 write_available=1124)
        stream.start = lambda: stream.calls.append("start")
        stream.stop = lambda: stream.calls.append("stop")
        stream.close = lambda: stream.calls.append("close")
        stream.write = stream.written.append
        self.streams.append(stream)
        return stream

    def _terminate(self):
        if not self.initialized:
            raise PortAudioError("PortAudio not initialized")
        self.initialized = False

    def _initialize(self):
        if self.initialize_errors:
            raise self.initialize_errors.pop(0)
        self.initialized = True
        self.starts += 1

    def _exit_handler(self):
        pass


@pytest.fixture
def library(monkeypatch):
    fake = FakeSounddevice()
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    return fake


def test_on_windows_it_takes_the_low_latency_path(library):
    opened = SounddeviceOutput().open()
    (stream,) = library.streams
    assert (opened.device, opened.latency) == ("device 4", 0.023)
    assert stream.options["device"] == 4
    assert stream.options["extra_settings"] == ("wasapi", True)
    assert (stream.options["samplerate"], stream.options["channels"], stream.options["dtype"]) == (48_000, 2, "int16")
    assert stream.calls == ["start"]


@pytest.mark.parametrize("hostapis", [
    ({"name": "ALSA", "default_output_device": 0},),
    ({"name": "MME", "default_output_device": 1}, {"name": "Windows WASAPI", "default_output_device": -1}),
])
def test_without_that_path_it_takes_the_default_output(library, hostapis):
    library.hostapis = hostapis
    SounddeviceOutput().open()
    assert library.streams[0].options["device"] is None
    assert library.streams[0].options["extra_settings"] is None


def test_it_closes_once_what_was_written_has_played(library):
    output = SounddeviceOutput()
    output.open()
    output.close()
    output.close()
    assert library.streams[0].calls == ["start", "stop", "close"]


def test_a_sound_goes_in_whole_in_one_call(library):
    output = SounddeviceOutput()
    output.open()
    samples = bytes(48_000)
    output.write(samples)
    assert library.streams[0].written == [samples]


def test_idle_keeps_little_silence_waiting_so_a_beep_gets_in_near_the_front(library):
    output = SounddeviceOutput()
    output.open()
    stream = library.streams[0]
    output.idle()
    assert stream.written == [bytes(256 * 4)]
    stream.write_available = 1124 - 400  # more than half the output would be silence ahead of the next beep
    output.idle()
    assert len(stream.written) == 1


def test_idle_notices_an_output_that_is_gone(library):
    output = SounddeviceOutput()
    output.open()
    library.streams[0].write = lambda _: (_ for _ in ()).throw(PortAudioError("unplugged"))
    with pytest.raises(SoundUnavailable, match="unplugged"):
        output.idle()


def test_a_new_default_output_is_noticed_within_a_second(library):
    now, default = [0.0], ["speakers"]
    output = SounddeviceOutput(default_output=lambda: default[0], clock=lambda: now[0])
    output.open()
    default[0] = "headset"
    output.idle()  # asking has a cost, so not on every look
    now[0] = 1.0
    with pytest.raises(OutputChanged):
        output.idle()
    output.close()
    output.open()
    now[0] = 2.0
    output.idle()


@pytest.mark.parametrize(("before", "after"), [("speakers", None), (None, None), ("speakers", "speakers")])
def test_no_answer_about_the_default_output_changes_nothing(library, before, after):
    now, default = [0.0], [before]
    output = SounddeviceOutput(default_output=lambda: default[0], clock=lambda: now[0])
    output.open()
    default[0] = after
    now[0] = 5.0
    output.idle()


def test_a_system_that_fails_to_answer_about_the_default_output_still_plays(library):
    def broken():
        raise OSError("no winmm")

    now = [0.0]
    output = SounddeviceOutput(default_output=broken, clock=lambda: now[0])
    output.open()
    now[0] = 1.0
    assert output.idle()


def test_a_default_output_known_only_after_opening_is_followed_from_then_on(library):
    now, default = [0.0], [None]
    output = SounddeviceOutput(default_output=lambda: default[0], clock=lambda: now[0])
    output.open()
    for at, answer in ((1.0, "speakers"), (2.0, "speakers")):
        now[0], default[0] = at, answer
        output.idle()
    now[0], default[0] = 3.0, "headset"
    with pytest.raises(OutputChanged):
        output.idle()


def test_opening_again_looks_for_the_outputs_there_are_now(library):
    output = SounddeviceOutput()
    output.open()
    assert library.starts == 1
    output.close()
    output.open()
    assert library.starts == 2


def test_a_restart_that_fails_once_does_not_silence_it_for_good(library):
    output = SounddeviceOutput()
    output.open()
    output.close()
    library.initialize_errors = [PortAudioError("busy")]
    with pytest.raises(SoundUnavailable, match="busy"):
        output.open()
    assert output.open().device == "device 4"


def test_an_output_that_starts_full_of_silence_is_learned_as_it_drains(library):
    output = SounddeviceOutput()
    output.open()
    stream = library.streams[0]
    for available, written in ((0, 0), (200, 0), (4000, 1), (3744, 2), (1900, 2)):
        stream.write_available = available
        output.idle()
        assert len(stream.written) == written, available


def test_an_output_that_drains_slowly_still_ends_with_little_silence(library):
    held = 4096
    library.latency = held / 48_000
    output = SounddeviceOutput()
    output.open()
    stream = library.streams[0]
    waiting = [held]
    stream.write = lambda samples: waiting.__setitem__(0, waiting[0] + len(samples) // 4)
    for _ in range(200):
        stream.write_available = held - waiting[0]
        output.idle()
        waiting[0] = max(0, waiting[0] - 240)
    assert waiting[0] <= held // 2


@pytest.mark.parametrize("modules", [{}, {"sounddevice": SimpleNamespace()}])
def test_abandoning_while_the_library_is_still_starting_never_waits_for_it(monkeypatch, modules):
    monkeypatch.delitem(sys.modules, "sounddevice", raising=False)
    for name, half_imported in modules.items():
        monkeypatch.setitem(sys.modules, name, half_imported)
    real_import = builtins.__import__

    def watched(name, *args, **kwargs):
        assert name != "sounddevice", "this import waits for the one in progress"
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", watched)
    SounddeviceOutput().abandon()


def test_an_abandoned_output_keeps_the_library_from_closing_under_it(library, monkeypatch):
    unregistered = []
    monkeypatch.setattr(atexit, "unregister", unregistered.append)
    output = SounddeviceOutput()
    output.open()
    output.abandon()
    assert unregistered == [library._exit_handler]


def test_a_failure_of_the_library_is_an_unavailable_output(library):
    library.fails_to_open = True
    with pytest.raises(SoundUnavailable, match="no device"):
        SounddeviceOutput().open()


def test_a_failure_to_write_is_an_unavailable_output(library):
    output = SounddeviceOutput()
    output.open()

    def fail(*_):
        raise PortAudioError("unplugged")

    library.streams[0].write = fail
    with pytest.raises(SoundUnavailable, match="unplugged"):
        output.write(b"1234")


@pytest.mark.parametrize(("error", "told"), [
    (ImportError("No module named sounddevice"), SoundLibraryMissing),
    (OSError("PortAudio library not found"), SoundLibraryMissing),
    (PortAudioError("Error initializing PortAudio"), SoundUnavailable),  # the library starts as it is imported
])
def test_a_missing_library_is_told_apart_from_one_that_fails_to_start(monkeypatch, error, told):
    monkeypatch.delitem(sys.modules, "sounddevice", raising=False)
    real_import = builtins.__import__

    def without_it(name, *args, **kwargs):
        if name == "sounddevice":
            raise error
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_it)
    with pytest.raises(SoundUnavailable) as raised:
        SounddeviceOutput().open()
    assert raised.type is told


def test_it_plays_on_this_computer():
    output = SounddeviceOutput()
    try:
        opened = output.open()
    except SoundUnavailable as error:
        pytest.skip(f"no sound output here: {error}")
    try:
        for _ in range(12):
            output.idle()
            output.write(bytes(256 * 4))
    finally:
        output.close()
    assert opened.device and 0 < opened.latency < 1
