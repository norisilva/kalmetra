import json
import socket
import time
from collections.abc import Callable

from kalmetra.care.application.alert_board import AlertBoard, ShownAlert
from kalmetra.care.domain.alerts import Alert, Topic
from kalmetra.care.domain.preferences import CarePreferences

FORMAT = 1
SAY_IT_IS_THERE_EVERY = 1.0


class BoardSender:
    """Sends the recorder's alerts to the API, another program on this computer.

    Always the whole board, on each change and once a second: a message that is lost, or an API that starts later,
    is made up for by the next one. Nothing waits for who receives it.
    """

    def __init__(self, port: int, clock: Callable[[], float] = time.time) -> None:
        self._address = ("127.0.0.1", port)
        self._clock = clock
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.setblocking(False)
        self._board = AlertBoard(first_id=int(clock() * 1000))  # so they also grow from one recording to the next
        self._state = "waiting"
        self._sent_at = float("-inf")

    def start(self) -> None:
        pass

    def apply(self, wanted: CarePreferences) -> None:
        pass  # what it shows is told by tick

    def announce(self, alert: Alert) -> None:
        self._board.announce(alert)
        self._send()

    def end(self, topic: Topic) -> None:
        if self._board.end(topic):
            self._send()

    def tick(self, playing: bool, enabled: bool) -> None:
        now = self._clock()
        state = "off" if not enabled else "playing" if playing else "waiting"
        changed, self._state = state != self._state, state
        if self._board.drop_over(now) or changed or not 0 <= now - self._sent_at < SAY_IT_IS_THERE_EVERY:
            self._send()

    def close(self) -> None:
        self._state = "absent"
        self._board = AlertBoard()
        self._send()
        self._socket.close()

    def _send(self) -> None:
        self._sent_at = self._clock()
        board = {"format": FORMAT, "state": self._state, "alerts": [_message(shown) for shown in self._board.shown()]}
        try:
            self._socket.sendto(json.dumps(board).encode(), self._address)
        except OSError:
            pass  # nobody is listening, or the system is out of room: the next one tells everything again


def _message(shown: ShownAlert) -> dict[str, object]:
    alert = shown.alert
    return {"id": shown.id, "alert": alert.text_key.removeprefix("care.alert."), "priority": alert.priority,
            "side": alert.side.value, "at": alert.at, "params": alert.params}
