import json
import socket

FORMAT = 1


class LocalChannel:
    """From the recorder to the API, another program on this computer. Nothing waits for who receives it."""

    def __init__(self, port: int) -> None:
        self._address = ("127.0.0.1", port)
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.setblocking(False)

    def send(self, message: dict[str, object]) -> None:
        try:
            self._socket.sendto(json.dumps({"format": FORMAT, **message}).encode(), self._address)
        except OSError:
            pass  # nobody is listening, or the system is out of room: the next one tells everything again

    def close(self) -> None:
        self._socket.close()


def state_of(playing: bool, enabled: bool) -> str:
    return "off" if not enabled else "playing" if playing else "waiting"
