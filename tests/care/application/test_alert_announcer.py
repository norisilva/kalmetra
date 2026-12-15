import logging

from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_rules import AlertRules, AlertSwitches
from kalmetra.care.domain.alerts import Flag, Signal, Topic
from tests.care.fakes import FakeTranslator, RecordingSink


def build(translator: FakeTranslator, sink: RecordingSink | None = None) -> tuple[AlertAnnouncer, RecordingSink]:
    sink = sink or RecordingSink()
    return AlertAnnouncer(translator, AlertRules(sink, AlertSwitches())), sink


def test_packet_goes_through_the_translator_then_the_rules_then_the_sink():
    translator = FakeTranslator([Signal(Topic.RED_FLAG, None, 5.0)])
    announcer, sink = build(translator)

    announcer.handle(5.0, b"packet")

    assert translator.calls == [(5.0, b"packet")]
    assert sink.keys == ["care.alert.red_flag"]


def test_a_translator_that_fails_never_raises_and_is_logged(caplog):
    announcer, sink = build(FakeTranslator(fails=True))

    with caplog.at_level(logging.ERROR):
        announcer.handle(1.0, b"packet")

    assert sink.alerts == []
    assert "translator" in caplog.text


def test_a_sink_that_fails_never_raises():
    announcer, _ = build(FakeTranslator([Signal(Topic.RED_FLAG, None, 1.0)]), RecordingSink(fails=True))

    announcer.handle(1.0, b"packet")


def test_tick_runs_the_repeats_on_the_clock_it_was_given():
    translator = FakeTranslator([Signal(Topic.IN_PIT_LANE, True, 0.0), Signal(Topic.PIT_LIMITER, True, 0.0)])
    now = [0.0]
    sink = RecordingSink()
    announcer = AlertAnnouncer(translator, AlertRules(sink, AlertSwitches()), clock=lambda: now[0])
    announcer.handle(0.0, b"a")
    translator.signals = [Signal(Topic.IN_PIT_LANE, False, 10.0)]
    announcer.handle(10.0, b"b")

    translator.signals = []
    announcer.handle(10.9, b"c")
    now[0] = 11.0
    announcer.tick()

    assert sink.keys == ["care.alert.pit_limiter_on"]


def test_one_signal_that_breaks_never_costs_the_rest_of_the_packet():
    translator = FakeTranslator([Signal(Topic.RED_FLAG, None, 1.0), Signal(Topic.LIGHTS_OUT, None, 1.0)])
    announcer, sink = build(translator, RecordingSink(fail_first=1))

    announcer.handle(1.0, b"packet")

    assert sink.keys == ["care.alert.lights_out"]


def test_packets_that_do_not_show_the_game_running_never_keep_a_repeated_alert_alive():
    translator = FakeTranslator([Signal(Topic.IN_PIT_LANE, True, 0.0), Signal(Topic.PIT_LIMITER, True, 0.0)])
    now = [0.0]
    sink = RecordingSink()
    announcer = AlertAnnouncer(translator, AlertRules(sink), clock=lambda: now[0])
    announcer.handle(0.0, b"a")
    translator.signals = [Signal(Topic.IN_PIT_LANE, False, 0.1)]
    announcer.handle(0.1, b"b")

    translator.signals = None  # paused, with the driver pressing buttons in the menu
    for tenth in range(2, 40):
        now[0] = tenth / 10
        announcer.handle(now[0], b"button")
        announcer.tick()

    assert sink.alerts == []
