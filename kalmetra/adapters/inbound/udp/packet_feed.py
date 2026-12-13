import queue
import socket
import threading
import time
from collections.abc import Callable

from kalmetra.application.ports import FeedClosed

MAX_DATAGRAM_BYTES = 2048
_FIRST_BACKOFF_SECONDS = 0.001
_MAX_BACKOFF_SECONDS = 0.05


class UdpPacketFeed:
    """Receives on its own thread and only timestamps and queues, so the game's packets are never left waiting."""

    def __init__(
        self,
        port: int,
        bind_address: str,
        queue_capacity: int = 60_000,
        receive_buffer_bytes: int = 8 * 1024 * 1024,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._socket = self._bind(bind_address, port, receive_buffer_bytes)
        self._queue: queue.Queue = queue.Queue(maxsize=queue_capacity)
        self._clock = clock
        self._closing = threading.Event()
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._receive_loop, name="kalmetra-udp", daemon=True)
        self.port: int = self._socket.getsockname()[1]
        self.received = 0
        self.dropped = 0
        self.receive_errors = 0

    @staticmethod
    def _bind(address: str, port: int, receive_buffer_bytes: int) -> socket.socket:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
            if exclusive is not None:
                sock.setsockopt(socket.SOL_SOCKET, exclusive, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, receive_buffer_bytes)
            sock.settimeout(0.25)
            sock.bind((address, port))
        except OSError:
            sock.close()
            raise
        return sock

    def start(self) -> None:
        self._thread.start()

    def next_packet(self, timeout: float) -> tuple[float, bytes] | None:
        if self._stopped.is_set():
            try:
                return self._queue.get_nowait()
            except queue.Empty:
                raise FeedClosed from None
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self) -> None:
        self._closing.set()
        if self._thread.is_alive():
            self._thread.join()
        self._stopped.set()
        self._socket.close()

    def _receive_loop(self) -> None:
        receive, now, enqueue = self._socket.recv, self._clock, self._queue.put_nowait
        backoff = 0.0
        while not self._closing.is_set():
            try:
                packet = receive(MAX_DATAGRAM_BYTES)
            except TimeoutError:
                continue
            except OSError:
                self.receive_errors += 1
                # Back off while errors repeat (e.g. network down) so a dead link never pins a core.
                backoff = min(max(backoff * 2, _FIRST_BACKOFF_SECONDS), _MAX_BACKOFF_SECONDS)
                time.sleep(backoff)
                continue
            backoff = 0.0
            self.received += 1
            try:
                enqueue((now(), packet))
            except queue.Full:
                self.dropped += 1
        self._stopped.set()
