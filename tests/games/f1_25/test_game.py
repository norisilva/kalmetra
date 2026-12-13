from kalmetra.domain.recording import SessionTimeouts
from kalmetra.games.f1_25.game import F125Game
from kalmetra.games.f1_25.packets import F1PacketType, PacketHeader


def header_bytes(packet_type: F1PacketType, session_uid: int, packet_format: int = 2026) -> bytes:
    return PacketHeader.from_values(
        packet_format, 25, 1, 27, 1, packet_type, session_uid, 12.5, 100, 100, 0, 255
    ).to_bytes()


def test_game_id_names_the_game():
    assert F125Game().game_id == "f1_25"


def test_packet_belongs_to_the_session_in_its_header():
    session = F125Game().session_of(header_bytes(F1PacketType.CAR_TELEMETRY, 0xABCDEF) + b"\x00" * 50)

    assert session.session_id == 0xABCDEF
    assert not session.ends_session


def test_final_classification_marks_the_end_of_the_session():
    assert F125Game().session_of(header_bytes(F1PacketType.FINAL_CLASSIFICATION, 42)).ends_session


def test_menu_packets_without_session_are_outside_any_session():
    assert F125Game().session_of(header_bytes(F1PacketType.LOBBY_INFO, 0)) is None


def test_packet_shorter_than_a_header_is_outside_any_session():
    assert F125Game().session_of(b"\x01\x02\x03") is None


def test_packets_in_another_telemetry_format_are_refused():
    assert F125Game().session_of(header_bytes(F1PacketType.CAR_TELEMETRY, 42, packet_format=2025)) is None


def test_unknown_packet_ids_are_refused():
    packet = bytearray(header_bytes(F1PacketType.CAR_TELEMETRY, 42))
    packet[6] = 99

    assert F125Game().session_of(bytes(packet)) is None


def test_session_label_is_the_session_uid_in_hex():
    assert F125Game().session_label(0xBC669339A25C924E) == "bc669339a25c924e"


def test_timeouts_cover_what_was_measured_in_real_sessions():
    timeouts = F125Game().session_timeouts

    assert isinstance(timeouts, SessionTimeouts)
    assert timeouts.quiet_after_end > 5.0
    assert timeouts.silence > 40.0
