import time
from collections.abc import Callable

from kalmetra.care.adapters.live.local_channel import LocalChannel, state_of
from kalmetra.care.adapters.live.signal_words import MOMENTS, word_of
from kalmetra.care.application.signal_board import Moment, SignalBoard
from kalmetra.care.domain.alerts import Signal, Topic

SAY_IT_IS_THERE_EVERY = 1.0
IN_NO_HURRY = frozenset({Topic.PIT_SPEED_MARGIN_KMH})  # changes with every packet in the pit lane


class SignalSender:
    """Sends what the game shows the driver to the API, whole, on each change and once a second."""

    def __init__(self, port: int, clock: Callable[[], float] = time.time) -> None:
        self._channel = LocalChannel(port)
        self._clock = clock
        self._board = SignalBoard(first_id=int(clock() * 1000))
        self._state = "waiting"
        self._unsent = False
        self._sent_at = float("-inf")

    def hear(self, signals: list[Signal]) -> None:
        if self._state == "off":
            return
        self._state = "playing"
        changed = {signal.topic for signal in signals if self._board.hear(signal)}
        self._unsent = self._unsent or bool(changed)
        if changed - IN_NO_HURRY:
            self._send()

    def tick(self, playing: bool, enabled: bool) -> None:
        now = self._clock()
        state = state_of(playing, enabled)
        changed, self._state = state != self._state, state
        if state != "playing":
            changed |= self._board.forget()
        changed |= self._board.drop_over(now)
        if changed or self._unsent or not 0 <= now - self._sent_at < SAY_IT_IS_THERE_EVERY:
            self._send()

    def close(self) -> None:
        self._state = "absent"
        self._board.forget()
        self._send()
        self._channel.close()

    def _send(self) -> None:
        self._sent_at, self._unsent = self._clock(), False
        self._channel.send({
            "state": self._state, "signals": {topic.value: word_of(value) for topic, value in self._board.states.items()},
            "moments": [_message(moment) for moment in self._board.moments]})


def _message(moment: Moment) -> dict[str, object]:
    return {"id": moment.id, "moment": MOMENTS[moment.topic], "at": moment.at,
            "params": {} if moment.value is None else {"count": moment.value}}
