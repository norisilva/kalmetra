from kalmetra.domain.recording import PacketSession, SessionTimeouts
from kalmetra.games.f1_25.classifier import F125SessionClassifier
from kalmetra.games.f1_25.fields import PACKET_FORMAT
from kalmetra.games.f1_25.packets import F1PacketType, PacketHeader
from kalmetra.games.f1_25.summarizer import F125SessionSummarizer

_NO_SESSION = 0  # menus and lobbies send packets with session UID 0


class F125Game:
    game_id = "f1_25"
    # Measured on 13 real captures: final results repeat for ~5 s, online races pause up to ~40 s.
    session_timeouts = SessionTimeouts(quiet_after_end=10.0, silence=120.0, takeover_packets=100)

    def session_of(self, packet: bytes) -> PacketSession | None:
        if len(packet) < PacketHeader.PACKET_LEN:
            return None
        header = PacketHeader(packet[: PacketHeader.PACKET_LEN])
        if (
            header.m_packetFormat != PACKET_FORMAT
            or not header.is_supported_packet_type
            or header.m_sessionUID == _NO_SESSION
        ):
            return None
        return PacketSession(
            header.m_sessionUID,
            ends_session=header.m_packetId == F1PacketType.FINAL_CLASSIFICATION,
        )

    def session_label(self, session_id: int) -> str:
        return f"{session_id:016x}"

    def new_classifier(self) -> F125SessionClassifier:
        return F125SessionClassifier()

    def new_summarizer(self) -> F125SessionSummarizer:
        return F125SessionSummarizer()
