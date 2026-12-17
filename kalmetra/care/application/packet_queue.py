import threading
from collections import deque


class PacketQueue:
    """Packets for the alerts line. A full queue loses its oldest: a late alert is worse than none."""

    def __init__(self, capacity: int = 512) -> None:
        self._packets: deque[tuple[float, bytes]] = deque(maxlen=capacity)
        self._arrived = threading.Event()
        self.dropped = 0

    def offer(self, received_at: float, packet: bytes) -> None:
        """Never waits: it runs on the thread that receives the game's packets."""
        packets = self._packets
        if len(packets) == packets.maxlen:
            self.dropped += 1
        packets.append((received_at, packet))
        if not self._arrived.is_set():  # setting it takes a lock the alerts line may be holding
            self._arrived.set()

    def next_packet(self, timeout: float) -> tuple[float, bytes] | None:
        try:
            return self._packets.popleft()
        except IndexError:
            pass
        self._arrived.wait(timeout)
        self._arrived.clear()
        try:
            return self._packets.popleft()
        except IndexError:
            return None
