import socket
from collections import Counter
from collections.abc import Sequence


class UnknownTarget(Exception):
    def __init__(self, host: str, reason: Exception) -> None:
        super().__init__(f"{host}: {reason}")
        self.host = host
        self.reason = reason


class UdpPacketSender:
    """Sends each packet to every target from a single socket; a target that fails never stops the others."""

    def __init__(self, targets: Sequence[tuple[str, int]]) -> None:
        # Resolved once: a name looked up for every packet would set the pace.
        self._targets = [(f"{host}:{port}", _address(host, port)) for host, port in targets]
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sent = 0
        self.failures: Counter[str] = Counter()
        self.last_errors: dict[str, str] = {}

    @property
    def outside_targets(self) -> list[str]:
        return [name for name, (ip, _) in self._targets if not ip.startswith("127.")]

    def send(self, packet: bytes) -> None:
        taken = False
        for name, address in self._targets:
            try:
                self._socket.sendto(packet, address)
                taken = True
            except OSError as error:
                self.failures[name] += 1
                self.last_errors[name] = error.strerror or str(error)
        self.sent += taken

    def close(self) -> None:
        self._socket.close()

    def __enter__(self) -> "UdpPacketSender":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def _address(host: str, port: int) -> tuple[str, int]:
    try:
        return socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_DGRAM)[0][4]
    except (OSError, UnicodeError) as error:  # UnicodeError: a name no computer can have, such as "a..b"
        raise UnknownTarget(host, error) from error
