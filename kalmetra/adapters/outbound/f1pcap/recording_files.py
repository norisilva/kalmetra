import lzma
import os
import re
import struct
from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from kalmetra.adapters.outbound.f1pcap.capture_format import CompressionMode, F1PktCapFileHeader
from kalmetra.adapters.outbound.f1pcap.file_claim import try_claim
from kalmetra.application.ports import SessionClassifier
from kalmetra.domain.recording import RecordingKey, SessionDetails

EXTENSION = ".f1pcap"
PARTIAL_SUFFIX = ".part"
RECOVERING_SUFFIX = ".recovering"
INTERRUPTED_SUFFIX = "_interrupted"
FORMAT_MAJOR_VERSION = 2
_STARTED_FORMAT = "%Y-%m-%d_%H-%M-%S"
_STARTED_LENGTH = len("2026-12-13_14-05-09")
_FRAME = struct.Struct("<dI")
_READ_CHUNK_BYTES = 64 * 1024  # small, so damage at the end of a file costs at most one chunk
_PART = re.compile(rf"_part(\d+)(?:{INTERRUPTED_SUFFIX})?{re.escape(EXTENSION)}$")


def _file_header(packet_count: int) -> bytes:
    return F1PktCapFileHeader(
        major_version=FORMAT_MAJOR_VERSION,
        minor_version=0,
        num_packets=packet_count,
        is_little_endian=True,
        compression_mode=CompressionMode.GLOBAL_LZMA,
    ).to_bytes()


class RecordingInUse(Exception):
    """Another Kalmetra process is writing or recovering this recording."""


class UnsupportedRecordingFormat(ValueError):
    pass


class DamagedRecording(Exception):
    """The file ends, or stops making sense, before its last packet."""


def _kind(details: SessionDetails | None) -> str:
    return f"_{details.session_type}_{details.track}" if details else ""


def recording_file_name(key: RecordingKey, started_at: float, details: SessionDetails | None = None) -> str:
    started = datetime.fromtimestamp(started_at).strftime(_STARTED_FORMAT)
    part = f"_part{key.part}" if key.part > 1 else ""
    return f"{started}_{key.game_id}{_kind(details)}_{key.session_label}{part}{EXTENSION}"


def recorded_game(path: Path, game_ids: Iterable[str]) -> str | None:
    rest = path.name[_STARTED_LENGTH + 1 :]
    longest_first = sorted(game_ids, key=len, reverse=True)  # "f1_25" must win over a future "f1"
    return next((game_id for game_id in longest_first if rest.startswith(f"{game_id}_")), None)


def _interrupted_file_name(partial: Path, game_id: str | None, details: SessionDetails | None) -> str:
    stem = partial.name.removesuffix(EXTENSION + PARTIAL_SUFFIX)
    if game_id is not None:
        game_end = _STARTED_LENGTH + 1 + len(game_id)
        stem = stem[:game_end] + _kind(details) + stem[game_end:]
    return f"{stem}{INTERRUPTED_SUFFIX}{EXTENSION}"


class StreamingCaptureWriter:
    """Compresses straight to disk, so memory stays flat however long the session runs."""

    def __init__(self, final_path: Path, compression_preset: int, partial_suffix: str = PARTIAL_SUFFIX) -> None:
        self._final_path = final_path
        self._partial_path = final_path.with_name(final_path.name + partial_suffix)
        claim = try_claim(self._partial_path)
        if claim is None:
            raise RecordingInUse(self._partial_path)
        self._claim = claim
        self._file = open(self._partial_path, "wb", buffering=0)  # unbuffered: a crash loses only what LZMA holds
        self._file.write(_file_header(packet_count=0))
        self._compressor = lzma.LZMACompressor(format=lzma.FORMAT_XZ, preset=compression_preset)
        self._packet_count = 0

    @property
    def packet_count(self) -> int:
        return self._packet_count

    def write(self, received_at: float, packet: bytes) -> None:
        compressed = self._compressor.compress(_FRAME.pack(received_at, len(packet)) + packet)
        if compressed:
            self._file.write(compressed)
        self._packet_count += 1

    def close(self, final_path: Path | None = None) -> str:
        final_path = final_path or self._final_path
        self._file.write(self._compressor.flush())
        self._file.seek(0)
        self._file.write(_file_header(self._packet_count))
        os.fsync(self._file.fileno())
        self._file.close()
        try:
            os.replace(self._partial_path, final_path)
        finally:
            self._claim.release()
        return str(final_path)

    def discard(self) -> None:
        self._file.close()
        self._partial_path.unlink()
        self._claim.release()


class SessionRecordingFile:
    """One session's recording, named after what the session was once it ends."""

    def __init__(self, directory: Path, key: RecordingKey, started_at: float, compression_preset: int) -> None:
        self._directory = directory
        self._key = key
        self._started_at = started_at
        self._writer = StreamingCaptureWriter(directory / recording_file_name(key, started_at), compression_preset)
        self.write = self._writer.write  # bound directly: this runs for every packet

    def close(self, details: SessionDetails | None = None) -> str:
        return self._writer.close(self._directory / recording_file_name(self._key, self._started_at, details))


class F1pcapRecordingSink:
    # Preset 4 measured on a real race: same size as 6 (+0.6%), half the CPU and half the encoder memory.
    def __init__(self, directory: Path, compression_preset: int = 4) -> None:
        self._directory = directory
        self._compression_preset = compression_preset
        directory.mkdir(parents=True, exist_ok=True)

    def open(self, key: RecordingKey, started_at: float) -> SessionRecordingFile:
        return SessionRecordingFile(self._directory, key, started_at, self._compression_preset)

    def interrupted_recordings(self) -> list[Path]:
        """Take this list before recording starts: afterwards the live recordings are partial files too."""
        return sorted(self._directory.glob(f"*{EXTENSION}{PARTIAL_SUFFIX}"))

    def recover(
        self, partial: Path, game_id: str | None = None, classifier: SessionClassifier | None = None
    ) -> Path | None:
        """Rewrites a recording cut short by a crash into a complete file with its packet count.

        Given the game and its classifier, the recovered file is named after what the session was.
        """
        claim = try_claim(partial)
        if claim is None:
            raise RecordingInUse(partial)
        try:
            return self._rewrite(partial, game_id, classifier) if partial.exists() else None
        finally:
            claim.release()

    def _rewrite(self, partial: Path, game_id: str | None, classifier: SessionClassifier | None) -> Path | None:
        writer = StreamingCaptureWriter(
            partial.with_name(_interrupted_file_name(partial, None, None)), self._compression_preset, RECOVERING_SUFFIX
        )
        try:
            for received_at, packet in read_packets(partial):
                writer.write(received_at, packet)
                if classifier is not None:
                    classifier.observe(packet)
        except UnsupportedRecordingFormat:
            writer.discard()
            raise
        except (lzma.LZMAError, EOFError, ValueError):
            pass  # a power cut leaves damaged bytes at the end; keep every packet before them
        except BaseException:
            writer.discard()
            raise
        if writer.packet_count:
            details = classifier.details() if classifier is not None else None
            recovered = Path(writer.close(partial.with_name(_interrupted_file_name(partial, game_id, details))))
        else:
            recovered = None
            writer.discard()
        partial.unlink()
        return recovered


def finished_recordings(directory: Path) -> list[Path]:
    return sorted(directory.glob(f"*{EXTENSION}"))


class F1pcapRecordingSource:
    def stamp(self, location: str) -> str:
        status = os.stat(location)
        return f"{status.st_size}:{status.st_mtime_ns}"

    def packets(self, location: str) -> Iterator[tuple[float, bytes]]:
        return read_packets(Path(location))

    def part(self, location: str) -> int:
        found = _PART.search(Path(location).name)
        return int(found[1]) if found else 1


class OpenRecording:
    """A recording kept open, read from its start as many times as asked."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._file = open(path, "rb")

    def packets(self) -> Iterator[tuple[float, bytes]]:
        """Raises DamagedRecording after the last readable packet when others are missing."""
        self._file.seek(0)
        header = _read_header(self._file, self._path)
        if header is None:
            return
        count = 0
        try:
            for count, item in enumerate(_read_body(self._file), start=1):
                yield item
        except (lzma.LZMAError, EOFError) as error:
            raise DamagedRecording(self._path) from error
        if count < header.num_packets:
            raise DamagedRecording(self._path)

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> "OpenRecording":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def read_packets(path: Path) -> Iterator[tuple[float, bytes]]:
    """Streams (received_at, packet); a cut file yields every complete packet before the cut."""
    with open(path, "rb") as file:
        if _read_header(file, path) is not None:
            yield from _read_body(file)


def _read_header(file: BinaryIO, path: Path) -> F1PktCapFileHeader | None:
    """None when the file was cut before its header was written: it has no packets."""
    header_bytes = file.read(F1PktCapFileHeader.HEADER_LEN)
    if len(header_bytes) < F1PktCapFileHeader.HEADER_LEN:
        return None
    try:
        header = F1PktCapFileHeader.from_bytes(header_bytes)
    except ValueError as error:
        raise UnsupportedRecordingFormat(f"unsupported recording format in {path}") from error
    if (
        header.compression_mode is not CompressionMode.GLOBAL_LZMA
        or header.major_version != FORMAT_MAJOR_VERSION
        or not header.is_little_endian
    ):
        raise UnsupportedRecordingFormat(f"unsupported recording format in {path}")
    return header


def _read_body(file: BinaryIO) -> Iterator[tuple[float, bytes]]:
    decompressor = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    buffer = bytearray()
    while not decompressor.eof and (chunk := file.read(_READ_CHUNK_BYTES)):
        buffer += decompressor.decompress(chunk)
        consumed = yield from _complete_frames(buffer)
        del buffer[:consumed]


def _complete_frames(buffer: bytearray) -> Iterator[tuple[float, bytes]]:
    position = 0
    while len(buffer) - position >= _FRAME.size:
        received_at, length = _FRAME.unpack_from(buffer, position)
        end = position + _FRAME.size + length
        if end > len(buffer):
            break
        yield received_at, bytes(buffer[position + _FRAME.size : end])
        position = end
    return position
