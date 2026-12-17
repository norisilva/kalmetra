import time
from collections.abc import Callable

from kalmetra.care.adapters.live.local_channel import LocalChannel, state_of
from kalmetra.care.application.alert_board import AlertBoard, ShownAlert
from kalmetra.care.domain.alerts import Alert, Topic
from kalmetra.care.domain.preferences import CarePreferences

SAY_IT_IS_THERE_EVERY = 1.0


class BoardSender:
    """Sends the recorder's alerts to the API.

    Always the whole board, on each change and once a second: a message that is lost, or an API that starts later,
    is made up for by the next one.
    """

    def __init__(self, port: int, clock: Callable[[], float] = time.time,
                 sound_counts: Callable[[], dict[str, int]] | None = None) -> None:
        self._channel = LocalChannel(port)
        self._clock = clock
        self._sound_counts = sound_counts
        self._board = AlertBoard(first_id=int(clock() * 1000))  # so they also grow from one recording to the next
        self._state = "waiting"
        self._sent_at = float("-inf")
        self._sound_sent_at = float("-inf")  # its own: alerts that repeat put off the board's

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
        state = state_of(playing, enabled)
        changed, self._state = state != self._state, state
        if self._board.drop_over(now) or changed or _is_due(self._sent_at, now):
            self._send()
        if changed or _is_due(self._sound_sent_at, now):
            self._sound_sent_at = now
            self._send_sound(self._sound_counts and self._sound_counts())

    def close(self) -> None:
        self._state = "absent"
        self._board = AlertBoard()
        self._send()
        self._send_sound(None)
        self._channel.close()

    def _send(self) -> None:
        self._sent_at = self._clock()
        self._channel.send({"state": self._state, "alerts": [_message(shown) for shown in self._board.shown()]})

    def _send_sound(self, counts: dict[str, int] | None) -> None:
        self._channel.send({"state": self._state, "sound": counts})


def _is_due(last: float, now: float) -> bool:
    return not 0 <= now - last < SAY_IT_IS_THERE_EVERY  # a clock set back counts too


def _message(shown: ShownAlert) -> dict[str, object]:
    alert = shown.alert
    return {"id": shown.id, "alert": alert.text_key.removeprefix("care.alert."), "priority": alert.priority,
            "side": alert.side.value, "at": alert.at, "params": alert.params}
