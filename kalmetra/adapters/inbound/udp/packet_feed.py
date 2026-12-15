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
    """Receives on its own thread and only timestamps and queues, so the game's packets are never left waiting.

    The tap gets every packet on that same thread, after it is queued for recording: it must return at once.
    """

    def __init__(
        self,
        port: int,
        bind_address: str,
        queue_capacity: int = 60_000,
        receive_buffer_bytes: int = 8 * 1024 * 1024,
        clock: Callable[[], float] = time.time,
        forward_port: int | None = None,
        tap: Callable[[float, bytes], None] | None = None,
    ) -> None:
        self._socket = self._bind(bind_address, port, receive_buffer_bytes)
        # A socket of its own: on Windows an unreachable port fails the next receive of the socket that sent to it.
        self._forward_socket = self._forwarding_socket() if forward_port else None
        self._forward_to = ("127.0.0.1", forward_port)
        self._queue: queue.Queue = queue.Queue(maxsize=queue_capacity)
        self._clock = clock
        self._closing = threading.Event()
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._receive_loop, name="kalmetra-udp", daemon=True)
        self.port: int = self._socket.getsockname()[1]
        self.received = 0
        self.dropped = 0
        self.receive_errors = 0
        self.forward_errors = 0
        self.tap_errors = 0
        self._tap = tap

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

    @staticmethod
    def _forwarding_socket() -> socket.socket:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setblocking(False)  # a slow other program costs it the packet, never the recorder its time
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
        if self._forward_socket is not None:
            self._forward_socket.close()

    def _receive_loop(self) -> None:
        receive, now, enqueue = self._socket.recv, self._clock, self._queue.put_nowait
        tap = self._tap
        forward, forward_to = (self._forward_socket.sendto if self._forward_socket else None), self._forward_to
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
            received_at = now()
            if forward is not None:
                try:
                    forward(packet, forward_to)
                except OSError:
                    self.forward_errors += 1  # the other program closed: the recording goes on
            try:
                enqueue((received_at, packet))
            except queue.Full:
                self.dropped += 1
            if tap is not None:
                try:
                    tap(received_at, packet)
                except Exception:
                    self.tap_errors += 1  # whoever listens in must never cost the recording a packet
        self._stopped.set()
