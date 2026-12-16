import atexit
import sys
from contextlib import suppress

from kalmetra.care.adapters.sound.audio_output import OpenedOutput, SoundLibraryMissing, SoundUnavailable
from kalmetra.care.adapters.sound.tones import CHANNELS, FRAME_BYTES, SAMPLE_RATE

_SILENT_FRAMES = 256  # 5.3 ms
_SILENCE = bytes(_SILENT_FRAMES * FRAME_BYTES)


class SounddeviceOutput:
    def __init__(self) -> None:
        self._stream = None
        self._capacity = 0
        self._opened_before = False

    def open(self) -> OpenedOutput:
        library = _library()
        try:
            if self._opened_before:
                # The library lists the devices once: without this, a headset plugged in later is never seen.
                with suppress(library.PortAudioError):  # already ended, when the last try failed to start it
                    library._terminate()
                library._initialize()
            self._opened_before = True
            device = _low_latency_device(library)
            self._stream = library.RawOutputStream(
                samplerate=SAMPLE_RATE, channels=CHANNELS, dtype="int16", device=device, latency="low",
                extra_settings=None if device is None else library.WasapiSettings(auto_convert=True))
            self._stream.start()
            self._capacity = round(self._stream.latency * SAMPLE_RATE)
            return OpenedOutput(library.query_devices(self._stream.device, "output")["name"], self._stream.latency)
        except library.PortAudioError as error:
            self.close()
            raise SoundUnavailable(str(error)) from error

    def write(self, samples: bytes) -> None:
        # In one call: the library feeds the device without needing Python's lock, so a busy recorder makes no holes.
        try:
            self._stream.write(samples)
        except _library().PortAudioError as error:
            raise SoundUnavailable(str(error)) from error

    def idle(self) -> bool:
        # Silence waiting in the output delays the next beep, and running out of silence is not heard.
        try:
            room = self._stream.write_available
        except _library().PortAudioError as error:
            raise SoundUnavailable(str(error)) from error
        self._capacity = max(self._capacity, room)  # some outputs hold more than the latency they tell
        if self._capacity - room + _SILENT_FRAMES > self._capacity // 2:
            return False
        self.write(_SILENCE)
        return True

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            stream.stop()
            stream.close()

    def abandon(self) -> None:
        # At exit the library frees what the stuck write still uses, which corrupts the memory of the process.
        # Not imported here: that would wait for an import stuck on the other thread, which has nothing to free yet.
        exit_handler = getattr(sys.modules.get("sounddevice"), "_exit_handler", None)
        if exit_handler is not None:
            atexit.unregister(exit_handler)


def _library():
    try:
        import sounddevice
    except (ImportError, OSError) as error:  # OSError: the Python package is there and PortAudio is not
        raise SoundLibraryMissing(str(error)) from error
    except Exception as error:  # importing it also starts PortAudio, whose error cannot be named before the import
        raise SoundUnavailable(str(error)) from error
    return sounddevice


def _low_latency_device(library) -> int | None:
    # Measured on Windows: the default path, MME, holds about 95 ms of sound, and WASAPI about 23 ms.
    for host in library.query_hostapis():
        if host["name"] == "Windows WASAPI" and host["default_output_device"] >= 0:
            return host["default_output_device"]
    return None
