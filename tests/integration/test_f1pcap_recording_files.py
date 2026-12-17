import lzma
from datetime import datetime
from pathlib import Path

import pytest

from kalmetra.adapters.outbound.f1pcap.capture_format import CompressionMode, F1PacketCapture, F1PktCapFileHeader
from kalmetra.adapters.outbound.f1pcap.file_claim import try_claim
from kalmetra.adapters.outbound.f1pcap.recording_files import (
    F1pcapRecordingSink,
    F1pcapRecordingSource,
    OpenRecording,
    RecordingInUse,
    UnsupportedRecordingFormat,
    read_packets,
    recorded_game,
)
from kalmetra.domain.recording import RecordingKey, SessionCategory, SessionDetails

STARTED_AT = datetime(2026, 12, 13, 14, 5, 9).timestamp()
KEY = RecordingKey("f1_25", 0xBC669339A25C924E, "bc669339a25c924e")


def packets(count: int) -> list[tuple[float, bytes]]:
    return [(STARTED_AT + i / 60, bytes([i % 256]) * (29 + i % 1400)) for i in range(count)]


def record(sink: F1pcapRecordingSink, key: RecordingKey, items: list[tuple[float, bytes]]) -> Path:
    writer = sink.open(key, STARTED_AT)
    for received_at, packet in items:
        writer.write(received_at, packet)
    return Path(writer.close())


@pytest.fixture
def sink(tmp_path: Path) -> F1pcapRecordingSink:
    return F1pcapRecordingSink(tmp_path)


def test_saved_recording_reads_back_with_every_packet_and_timestamp(sink):
    items = packets(2000)

    capture = F1PacketCapture(file_name=str(record(sink, KEY, items)))

    assert list(capture.getPackets()) == items
    assert capture.getNumPackets() == 2000


def test_file_name_carries_start_time_game_and_session(sink, tmp_path):
    path = record(sink, KEY, packets(1))

    assert path == tmp_path / "2026-12-13_14-05-09_f1_25_bc669339a25c924e.f1pcap"


def test_a_classified_session_is_named_by_its_type_and_track(sink, tmp_path):
    writer = sink.open(KEY, STARTED_AT)
    writer.write(STARTED_AT, b"x" * 40)

    path = Path(writer.close(SessionDetails(SessionCategory.RACE, "one-shot-qualifying", "abu-dhabi", online=False)))

    assert path == tmp_path / "2026-12-13_14-05-09_f1_25_one-shot-qualifying_abu-dhabi_bc669339a25c924e.f1pcap"
    assert [p.name for p in tmp_path.iterdir()] == [path.name]


def test_later_parts_of_a_session_get_their_own_file(sink):
    path = record(sink, RecordingKey("f1_25", 1, "0000000000000001", part=2), packets(1))

    assert path.name.endswith("_0000000000000001_part2.f1pcap")


def test_recording_in_progress_lives_in_a_partial_file(sink, tmp_path):
    writer = sink.open(KEY, STARTED_AT)
    writer.write(STARTED_AT, b"x" * 40)

    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".claim", ".part"]
    writer.close()
    assert [p.suffix for p in tmp_path.iterdir()] == [".f1pcap"]


def simulate_crash_mid_recording(path: Path) -> None:
    data = path.read_bytes()
    path.unlink()
    path.with_name(path.name + ".part").write_bytes(data[: len(data) // 2])


def recover_everything(directory: Path) -> list[Path]:
    sink = F1pcapRecordingSink(directory)
    return [path for partial in sink.interrupted_recordings() if (path := sink.recover(partial))]


def test_interrupted_recordings_are_recovered_as_readable_files(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(5000)))

    recovered = recover_everything(tmp_path)

    assert [p.name for p in recovered] == ["2026-12-13_14-05-09_f1_25_bc669339a25c924e_interrupted.f1pcap"]
    assert list(tmp_path.glob("*.part")) == []


def test_recovered_recording_is_a_complete_file_with_its_packet_count(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(5000)))
    expected = list(read_packets(next(tmp_path.glob("*.part"))))

    recovered = recover_everything(tmp_path)[0]

    data = recovered.read_bytes()
    header = F1PktCapFileHeader.from_bytes(data[: F1PktCapFileHeader.HEADER_LEN])
    assert header.num_packets == len(expected) > 0
    assert lzma.decompress(data[F1PktCapFileHeader.HEADER_LEN :])
    assert list(read_packets(recovered)) == expected


def test_packets_stream_back_without_loading_the_whole_file(sink):
    items = packets(3000)

    assert list(read_packets(record(sink, KEY, items))) == items


def test_streaming_a_cut_file_yields_every_complete_packet(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(5000)))
    partial = next(tmp_path.glob("*.part"))

    streamed = list(read_packets(partial))

    assert 0 < len(streamed) < 5000
    assert streamed == packets(5000)[: len(streamed)]


def test_big_endian_recordings_are_refused(tmp_path):
    path = tmp_path / "big.f1pcap"
    header = F1PktCapFileHeader(2, 0, 0, is_little_endian=False, compression_mode=CompressionMode.GLOBAL_LZMA)
    path.write_bytes(header.to_bytes() + lzma.compress(b""))

    with pytest.raises(ValueError):
        list(read_packets(path))


def test_a_recording_with_a_corrupt_tail_keeps_the_packets_before_it(sink, tmp_path):
    path = record(sink, KEY, packets(20000))
    data = path.read_bytes()
    path.unlink()
    cut = len(data) * 3 // 4
    path.with_name(path.name + ".part").write_bytes(data[:cut] + b"\x00" * (len(data) - cut))

    recovered = recover_everything(tmp_path)

    assert len(recovered) == 1
    streamed = list(read_packets(recovered[0]))
    assert 0 < len(streamed) < 20000
    assert streamed == packets(20000)[: len(streamed)]
    assert list(tmp_path.glob("*.part")) == []


def test_a_recording_without_packets_is_discarded(tmp_path):
    header_only = F1PktCapFileHeader(2, 0, 0, is_little_endian=True, compression_mode=CompressionMode.GLOBAL_LZMA)
    (tmp_path / "2026-12-13_14-05-09_f1_25_0000000000000001.f1pcap.part").write_bytes(header_only.to_bytes())

    assert recover_everything(tmp_path) == []
    assert list(tmp_path.iterdir()) == []


def test_a_recovery_cut_short_is_redone_from_the_original(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(5000)))
    leftover = tmp_path / "2026-12-13_14-05-09_f1_25_bc669339a25c924e_interrupted.f1pcap.recovering"
    leftover.write_bytes(b"half written")

    recovered = recover_everything(tmp_path)

    assert [p.name for p in recovered] == ["2026-12-13_14-05-09_f1_25_bc669339a25c924e_interrupted.f1pcap"]
    assert sorted(p.name for p in tmp_path.iterdir()) == [recovered[0].name]


def test_recordings_in_progress_are_not_taken_for_interrupted_ones(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(100)))
    leftovers = sink.interrupted_recordings()
    live = sink.open(RecordingKey("f1_25", 2, "0000000000000002"), STARTED_AT)

    for leftover in leftovers:
        sink.recover(leftover)

    assert len(list(tmp_path.glob("*.part"))) == 1
    live.close()


def test_a_live_recording_is_never_recovered(sink, tmp_path):
    live = sink.open(KEY, STARTED_AT)
    live.write(STARTED_AT, b"x" * 40)
    partial = next(tmp_path.glob("*.part"))

    with pytest.raises(RecordingInUse):
        sink.recover(partial)

    assert partial.exists()
    assert Path(live.close()).exists()


def test_a_recording_already_being_recovered_is_left_to_that_recovery(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(100)))
    partial = next(tmp_path.glob("*.part"))
    other_recovery = try_claim(partial)

    with pytest.raises(RecordingInUse):
        sink.recover(partial)

    assert partial.exists()
    other_recovery.release()


def test_a_recording_recovered_meanwhile_is_skipped(sink, tmp_path):
    assert sink.recover(tmp_path / "gone.f1pcap.part") is None


def test_saving_and_recovering_leave_no_claim_files(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(100)))

    recover_everything(tmp_path)

    assert list(tmp_path.glob("*.claim")) == []


def test_a_recording_in_an_unknown_format_is_kept_untouched(tmp_path):
    future = F1PktCapFileHeader(3, 0, 0, is_little_endian=True, compression_mode=CompressionMode.GLOBAL_LZMA)
    partial = tmp_path / "2026-12-13_14-05-09_f1_25_0000000000000001.f1pcap.part"
    partial.write_bytes(future.to_bytes() + lzma.compress(b""))

    with pytest.raises(UnsupportedRecordingFormat):
        F1pcapRecordingSink(tmp_path).recover(partial)

    assert sorted(p.name for p in tmp_path.iterdir()) == [partial.name]


def test_a_failed_save_releases_the_recording(sink, tmp_path, monkeypatch):
    writer = sink.open(KEY, STARTED_AT)
    partial = next(tmp_path.glob("*.part"))

    def disk_full(source, destination):
        raise OSError("disk full")

    monkeypatch.setattr("kalmetra.adapters.outbound.f1pcap.recording_files.os.replace", disk_full)
    with pytest.raises(OSError):
        writer.close()

    claim = try_claim(partial)
    assert claim is not None
    claim.release()


def test_a_recording_cut_before_its_header_is_discarded(tmp_path):
    (tmp_path / "2026-12-13_14-05-09_f1_25_0000000000000001.f1pcap.part").write_bytes(b"F1U")

    assert recover_everything(tmp_path) == []
    assert list(tmp_path.iterdir()) == []


class CountingClassifier:
    def __init__(self) -> None:
        self.observed = 0

    def observe(self, packet: bytes) -> None:
        self.observed += 1

    def details(self) -> SessionDetails:
        return SessionDetails(SessionCategory.RACE, "race", "jeddah", online=False)


def test_a_recovered_recording_is_classified_from_the_packets_it_kept(sink, tmp_path):
    simulate_crash_mid_recording(record(sink, KEY, packets(5000)))
    partial = next(tmp_path.glob("*.part"))
    kept = len(list(read_packets(partial)))
    classifier = CountingClassifier()

    recovered = sink.recover(partial, "f1_25", classifier)

    assert recovered.name == "2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e_interrupted.f1pcap"
    assert classifier.observed == kept


def test_the_longest_matching_game_id_owns_a_recording():
    path = Path("2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e.f1pcap.part")

    assert recorded_game(path, ["f1", "f1_25"]) == "f1_25"
    assert recorded_game(path, ["acc"]) is None


@pytest.mark.parametrize("name, part", [
    ("2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e.f1pcap", 1),
    ("2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e_part2.f1pcap", 2),
    ("2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e_part3_interrupted.f1pcap", 3),
])
def test_the_part_of_a_session_comes_from_the_file_name(name, part):
    assert F1pcapRecordingSource().part(name) == part


def test_an_open_recording_starts_over_without_opening_the_file_again(sink, monkeypatch):
    items = packets(2000)
    path = record(sink, KEY, items)

    with OpenRecording(path) as recording:
        with monkeypatch.context() as patched:
            patched.setattr("builtins.open", lambda *args, **kwargs: pytest.fail("opened the file again"))
            assert next(iter(recording.packets())) == items[0]
            assert list(recording.packets()) == items
            assert list(recording.packets()) == items

    path.unlink()  # on Windows this fails while the file is open
