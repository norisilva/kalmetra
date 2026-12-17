from kalmetra.care.adapters.sound.playback_log import Outcome, PlaybackLog
from tests.care.adapters.sound.fakes import an_alert


def test_it_counts_everything_and_keeps_only_the_latest():
    log = PlaybackLog(size=2)
    for at in (100.0, 100.1, 100.2):
        log.add(an_alert(), at, Outcome.PLAYED)
    log.add(an_alert("rule"), 100.3, Outcome.EXPIRED)
    assert log.counts() == {Outcome.PLAYED: 3, Outcome.EXPIRED: 1, Outcome.QUEUE_FULL: 0, Outcome.MUTED: 0,
                            Outcome.NO_OUTPUT: 0}
    assert [(event.text_key, event.at) for event in log.latest()] == [("care.alert.blue_flag", 100.2),
                                                                      ("care.alert.rule", 100.3)]


def test_an_event_tells_how_long_the_alert_waited():
    log = PlaybackLog()
    log.add(an_alert(at=100.0), 100.25, Outcome.PLAYED)
    assert log.latest()[0].waited == 0.25
