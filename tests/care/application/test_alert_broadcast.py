import pytest

from kalmetra.care.application.alert_broadcast import AlertBroadcast
from kalmetra.care.domain.alerts import Topic
from tests.care.adapters.sound.fakes import an_alert


class Sink:
    def __init__(self, broken: bool = False) -> None:
        self.told = []
        self._broken = broken

    def announce(self, alert) -> None:
        self._tell(alert)

    def end(self, topic) -> None:
        self._tell(topic)

    def _tell(self, what) -> None:
        if self._broken:
            raise RuntimeError("broken sink")
        self.told.append(what)


def test_every_output_gets_every_alert_and_its_end():
    sinks = [Sink(), Sink()]
    broadcast = AlertBroadcast(sinks)
    blue = an_alert()
    broadcast.announce(blue)
    broadcast.end(Topic.FLAG)
    assert [sink.told for sink in sinks] == [[blue, Topic.FLAG]] * 2


def test_a_broken_output_never_silences_another_and_is_still_told():
    working = Sink()
    broadcast = AlertBroadcast([Sink(broken=True), working])
    blue = an_alert()
    with pytest.raises(RuntimeError, match="broken sink"):
        broadcast.announce(blue)
    with pytest.raises(RuntimeError, match="broken sink"):
        broadcast.end(Topic.FLAG)
    assert working.told == [blue, Topic.FLAG]
