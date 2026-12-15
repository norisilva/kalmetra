from kalmetra.care.domain.alerts import Alert, Signal, Topic


class RecordingSink:
    def __init__(self, fails: bool = False, fail_first: int = 0) -> None:
        self.alerts: list[Alert] = []
        self.ended: list[Topic] = []
        self._fails = fails
        self._fail_first = fail_first
        self.end_fails = False

    def announce(self, alert: Alert) -> None:
        if self._fail_first:
            self._fail_first -= 1
            raise RuntimeError("sink bug")
        if self._fails:
            raise RuntimeError("sink bug")
        self.alerts.append(alert)

    def end(self, topic: Topic) -> None:
        if self.end_fails:
            raise RuntimeError("sink bug")
        self.ended.append(topic)

    @property
    def keys(self) -> list[str]:
        return [alert.text_key for alert in self.alerts]


class FakeTranslator:
    def __init__(self, signals: list[Signal] | None = None, fails: bool = False) -> None:
        self.signals: list[Signal] | None = signals or []
        self.calls: list[tuple[float, bytes]] = []
        self._fails = fails

    def signals_of(self, received_at: float, packet: bytes) -> list[Signal] | None:
        self.calls.append((received_at, packet))
        if self._fails:
            raise ValueError("unreadable packet")
        return self.signals
