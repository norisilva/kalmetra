import pytest

from kalmetra.care.application.alert_rules import ALERT_SPECS, AlertRules
from kalmetra.care.application.alert_switches import AlertSwitches
from kalmetra.care.domain.alerts import Alongside, Flag, OvertakeAid, SafetyCar, Side, Signal, Topic
from tests.care.fakes import RecordingSink


def make(switches: AlertSwitches = AlertSwitches()) -> tuple[AlertRules, RecordingSink]:
    sink = RecordingSink()
    return AlertRules(sink, switches), sink


def feed(rules: AlertRules, *signals: tuple[Topic, object, float]) -> None:
    rules.feed([Signal(topic, value, at) for topic, value, at in signals])


def primed(rules: AlertRules, topic: Topic, value: object, at: float = 0.0) -> None:
    feed(rules, (topic, value, at))


def test_first_reading_only_marks_the_starting_value():
    rules, sink = make()

    primed(rules, Topic.FLAG, Flag.BLUE)

    assert sink.alerts == []


@pytest.mark.parametrize(("topic", "start", "changed", "key"), [
    (Topic.FLAG, Flag.NONE, Flag.BLUE, "blue_flag"),
    (Topic.FLAG, Flag.NONE, Flag.YELLOW, "yellow_flag"),
    (Topic.SAFETY_CAR, SafetyCar.NONE, SafetyCar.FULL, "safety_car"),
    (Topic.SAFETY_CAR, SafetyCar.NONE, SafetyCar.VIRTUAL, "virtual_safety_car"),
    (Topic.OVERTAKE_AID, OvertakeAid.NONE, OvertakeAid.ENERGY, "overtake_aid"),
    (Topic.OVERTAKE_AID, OvertakeAid.NONE, OvertakeAid.WING, "overtake_aid"),
    (Topic.PENDING_PENALTIES, 0, 1, "penalty_pending"),
    (Topic.TRACK_LIMIT_WARNINGS, 0, 1, "track_limit_warning"),
    (Topic.LAP_INVALID, False, True, "lap_invalidated"),
])
def test_a_change_raises_its_alert_with_the_priority_and_deadline_of_the_table(topic, start, changed, key):
    rules, sink = make()
    primed(rules, topic, start)

    feed(rules, (topic, changed, 10.0))

    alert = sink.alerts[0]
    spec = ALERT_SPECS[key]
    assert alert.text_key == f"care.alert.{key}"
    assert alert.priority == spec.priority
    assert alert.expires_at == pytest.approx(10.0 + spec.deadline)
    assert alert.side is Side.BOTH


def test_an_alert_of_a_moment_says_how_long_it_is_shown_and_one_that_lasts_does_not():
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.FLAG, Flag.BLUE, 1.0), (Topic.LIGHTS_OUT, None, 2.0))

    assert [alert.shown_for for alert in sink.alerts] == [None, 5.0]


def test_it_knows_whether_the_game_is_playing():
    rules, _ = make()
    assert not rules.playing
    rules.heard(1.0)
    rules.tick(1.4)
    assert rules.playing
    rules.tick(1.6)
    assert not rules.playing
    rules.heard(2.0)
    assert rules.playing


def test_the_same_value_again_raises_nothing():
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.FLAG, Flag.BLUE, 1.0), (Topic.FLAG, Flag.BLUE, 2.0))

    assert sink.keys == ["care.alert.blue_flag"]


def test_going_back_to_normal_ends_the_alert_without_a_new_one():
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.FLAG, Flag.BLUE, 1.0), (Topic.FLAG, Flag.NONE, 2.0))

    assert sink.keys == ["care.alert.blue_flag"]
    assert sink.ended == [Topic.FLAG]


def test_a_value_that_is_not_known_for_a_while_changes_no_alert():
    rules, sink = make()
    primed(rules, Topic.FLAG, None)
    feed(rules, (Topic.FLAG, Flag.YELLOW, 1.0))
    assert sink.alerts == []  # still the first reading
    feed(rules, (Topic.FLAG, Flag.BLUE, 2.0), (Topic.FLAG, None, 3.0), (Topic.FLAG, Flag.BLUE, 4.0))

    assert (sink.keys, sink.ended) == (["care.alert.blue_flag"], [])


def test_penalties_and_warnings_only_raise_when_they_go_up():
    rules, sink = make()
    primed(rules, Topic.PENDING_PENALTIES, 2)
    feed(rules, (Topic.PENDING_PENALTIES, 1, 1.0))

    assert sink.alerts == []


def test_track_limit_warning_carries_its_count():
    rules, sink = make()
    primed(rules, Topic.TRACK_LIMIT_WARNINGS, 0)
    feed(rules, (Topic.TRACK_LIMIT_WARNINGS, 2, 1.0))

    assert sink.alerts[0].params == {"count": 2}


def test_moments_always_raise_even_as_the_first_reading():
    rules, sink = make()

    feed(rules, (Topic.START_LIGHTS, 3, 1.0), (Topic.LIGHTS_OUT, None, 2.0), (Topic.RED_FLAG, None, 3.0))

    assert sink.keys == ["care.alert.start_light", "care.alert.lights_out", "care.alert.red_flag"]
    assert sink.alerts[0].params == {"count": 3}


def test_yellow_flag_is_silent_under_the_safety_car():
    rules, sink = make()
    primed(rules, Topic.SAFETY_CAR, SafetyCar.NONE)
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.SAFETY_CAR, SafetyCar.FULL, 1.0), (Topic.FLAG, Flag.YELLOW, 2.0))

    assert sink.keys == ["care.alert.safety_car"]


def test_overtake_aid_is_silent_under_yellow_flag_and_safety_car():
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE)
    primed(rules, Topic.OVERTAKE_AID, OvertakeAid.NONE)
    feed(rules, (Topic.FLAG, Flag.YELLOW, 1.0), (Topic.OVERTAKE_AID, OvertakeAid.ENERGY, 2.0))

    assert sink.keys == ["care.alert.yellow_flag"]


def test_session_reset_makes_the_next_reading_a_starting_value_again():
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.SESSION_RESET, None, 1.0), (Topic.FLAG, Flag.BLUE, 2.0))

    assert sink.alerts == []


def test_silence_for_half_a_second_makes_the_next_reading_a_starting_value_again():
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE, at=0.0)
    rules.heard(0.0)
    rules.tick(0.6)
    feed(rules, (Topic.FLAG, Flag.BLUE, 0.7))

    assert sink.alerts == []


def test_master_switch_and_per_alert_switch_stop_the_alert():
    rules, sink = make(AlertSwitches(enabled=False))
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.FLAG, Flag.BLUE, 1.0))
    muted, muted_sink = make(AlertSwitches(muted=frozenset({"blue_flag"})))
    primed(muted, Topic.FLAG, Flag.NONE)
    feed(muted, (Topic.FLAG, Flag.BLUE, 1.0), (Topic.FLAG, Flag.YELLOW, 2.0))

    assert sink.alerts == []
    assert muted_sink.keys == ["care.alert.yellow_flag"]


def tick(rules: AlertRules, now: float) -> None:
    rules.heard(now)  # packets keep arriving: only a change makes a signal
    rules.tick(now)


def pit_exit(rules: AlertRules, at: float, limiter: bool = True) -> None:
    primed(rules, Topic.IN_PIT_LANE, True)
    primed(rules, Topic.PIT_LIMITER, limiter)
    feed(rules, (Topic.IN_PIT_LANE, False, at))


def test_limiter_left_on_after_the_pit_lane_alerts_after_one_second_then_every_two():
    rules, sink = make()
    pit_exit(rules, 10.0)

    tick(rules, 10.9)
    assert sink.alerts == []
    tick(rules, 11.0)
    tick(rules, 12.9)
    tick(rules, 13.0)

    assert sink.keys == ["care.alert.pit_limiter_on"] * 2


def test_limiter_turned_off_stops_the_repeats():
    rules, sink = make()
    pit_exit(rules, 10.0)
    tick(rules, 11.0)
    feed(rules, (Topic.PIT_LIMITER, False, 11.5))
    tick(rules, 13.5)

    assert len(sink.alerts) == 1
    assert Topic.PIT_LIMITER in sink.ended


def test_limiter_turned_off_before_one_second_never_alerts():
    rules, sink = make()
    pit_exit(rules, 10.0)
    feed(rules, (Topic.PIT_LIMITER, False, 10.5))
    tick(rules, 11.5)

    assert sink.alerts == []


def test_leaving_the_pit_lane_with_the_limiter_off_raises_nothing():
    rules, sink = make()
    pit_exit(rules, 10.0, limiter=False)
    tick(rules, 12.0)

    assert sink.alerts == []


def test_repeats_stop_when_packets_stop():
    rules, sink = make()
    pit_exit(rules, 10.0)
    tick(rules, 11.0)
    rules.tick(14.0)

    assert len(sink.alerts) == 1


def test_speeding_in_the_pit_lane_alerts_then_repeats_each_second_until_it_drops_below_minus_two():
    rules, sink = make()
    primed(rules, Topic.PIT_SPEED_MARGIN_KMH, -5.0)
    feed(rules, (Topic.PIT_SPEED_MARGIN_KMH, 1.0, 1.0))
    tick(rules, 1.5)
    tick(rules, 2.0)
    tick(rules, 2.9)
    tick(rules, 3.0)
    feed(rules, (Topic.PIT_SPEED_MARGIN_KMH, -1.0, 3.2))
    tick(rules, 4.0)
    feed(rules, (Topic.PIT_SPEED_MARGIN_KMH, -3.0, 4.2))
    feed(rules, (Topic.PIT_SPEED_MARGIN_KMH, 1.0, 5.0))

    assert [alert.at for alert in sink.alerts] == [1.0, 2.0, 3.0, 5.0]
    assert sink.ended == [Topic.PIT_SPEED_MARGIN_KMH]


def test_a_steady_speed_over_the_limit_keeps_repeating_without_new_signals():
    rules, sink = make()
    primed(rules, Topic.PIT_SPEED_MARGIN_KMH, -5.0)
    feed(rules, (Topic.PIT_SPEED_MARGIN_KMH, 2.0, 1.0))
    for now in (2.0, 3.0, 4.0):
        tick(rules, now)

    assert len(sink.alerts) == 4


def test_a_first_reading_over_the_pit_limit_only_marks():
    rules, sink = make()
    primed(rules, Topic.PIT_SPEED_MARGIN_KMH, 5.0)
    feed(rules, (Topic.PIT_SPEED_MARGIN_KMH, 5.0, 0.1), (Topic.PIT_SPEED_MARGIN_KMH, 6.0, 0.2))
    tick(rules, 3.0)

    assert sink.alerts == []


def test_entering_the_pit_lane_over_the_limit_alerts():
    rules, sink = make()
    primed(rules, Topic.PIT_SPEED_MARGIN_KMH, None)
    feed(rules, (Topic.PIT_SPEED_MARGIN_KMH, 9.0, 1.0))

    assert sink.keys == ["care.alert.pit_speeding"]


def test_entering_the_pit_lane_again_ends_the_limiter_alert_and_gives_a_new_grace_second():
    rules, sink = make()
    pit_exit(rules, 10.0)
    tick(rules, 11.0)
    feed(rules, (Topic.IN_PIT_LANE, True, 20.0))
    feed(rules, (Topic.IN_PIT_LANE, False, 30.0))
    tick(rules, 30.5)
    assert len(sink.alerts) == 1
    tick(rules, 31.0)

    assert len(sink.alerts) == 2
    assert Topic.PIT_LIMITER in sink.ended


@pytest.mark.parametrize("interruption", [(Topic.SESSION_RESET, None), None])
def test_alerts_that_last_are_ended_when_the_session_resets_or_packets_stop(interruption):
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE)
    rules.heard(1.0)
    feed(rules, (Topic.FLAG, Flag.BLUE, 1.0))

    if interruption:
        feed(rules, (*interruption, 1.2))
    else:
        rules.tick(2.0)

    assert sink.ended == [Topic.FLAG]


def test_ending_is_sent_only_for_alerts_that_were_raised():
    rules, sink = make()
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.FLAG, Flag.GREEN, 1.0))
    rules.heard(1.0)
    rules.tick(3.0)

    assert sink.ended == []


def test_silence_that_comes_right_after_a_session_reset_still_stops_the_limiter():
    rules, sink = make()
    pit_exit(rules, 10.0)
    rules.heard(10.0)
    feed(rules, (Topic.SESSION_RESET, None, 10.1))
    feed(rules, (Topic.IN_PIT_LANE, True, 10.2), (Topic.PIT_LIMITER, True, 10.2), (Topic.IN_PIT_LANE, False, 10.3))
    tick(rules, 11.5)
    assert len(sink.alerts) == 1
    rules.tick(14.0)

    assert Topic.PIT_LIMITER in sink.ended
    assert len(sink.alerts) == 1


def test_every_alert_in_the_table_has_text_in_english_and_portuguese():
    import json
    from importlib.resources import files

    for language in ("en", "pt-BR"):
        messages = json.loads(files("kalmetra.care.locales").joinpath(f"{language}.json").read_text("utf-8"))
        for key in ALERT_SPECS:
            assert f"care.alert.{key}" in messages, (language, key)


@pytest.mark.parametrize(("switches", "topic", "before", "after"), [
    (AlertSwitches(), Topic.FLAG, Flag.BLUE, Flag.YELLOW),
    (AlertSwitches(muted=frozenset({"yellow_flag"})), Topic.FLAG, Flag.BLUE, Flag.YELLOW),
    (AlertSwitches(muted=frozenset({"virtual_safety_car"})), Topic.SAFETY_CAR, SafetyCar.FULL, SafetyCar.VIRTUAL),
])
def test_an_alert_ends_when_its_state_turns_into_one_that_stays_silent(switches, topic, before, after):
    rules, sink = make(switches)
    if topic is Topic.FLAG and not switches.muted:
        primed(rules, Topic.SAFETY_CAR, SafetyCar.FULL)  # what silences the yellow flag
    primed(rules, topic, type(before).NONE)
    feed(rules, (topic, before, 1.0), (topic, after, 2.0))

    assert len(sink.alerts) == 1
    assert sink.ended == [topic]


def test_a_sink_that_fails_to_end_never_keeps_the_old_session_in_memory():
    rules, sink = make()
    primed(rules, Topic.LAP_INVALID, False)
    primed(rules, Topic.FLAG, Flag.NONE)
    feed(rules, (Topic.FLAG, Flag.BLUE, 1.0))
    sink.end_fails = True
    with pytest.raises(RuntimeError):
        feed(rules, (Topic.SESSION_RESET, None, 2.0))
    feed(rules, (Topic.LAP_INVALID, True, 2.1))

    assert sink.keys == ["care.alert.blue_flag"]


def test_alerts_switched_off_while_open_end_and_the_others_stay():
    sink = RecordingSink()
    rules = AlertRules(sink)
    rules.feed([Signal(Topic.FLAG, Flag.NONE, 1.0), Signal(Topic.SAFETY_CAR, SafetyCar.NONE, 1.0)])
    rules.feed([Signal(Topic.SAFETY_CAR, SafetyCar.FULL, 2.0), Signal(Topic.FLAG, Flag.BLUE, 2.0)])
    rules.switch(AlertSwitches(muted=frozenset({"blue_flag"})))
    assert sink.ended == [Topic.FLAG]
    rules.switch(AlertSwitches(enabled=False))
    assert sink.ended == [Topic.FLAG, Topic.SAFETY_CAR]
    rules.switch(AlertSwitches())
    rules.feed([Signal(Topic.FLAG, Flag.NONE, 3.0), Signal(Topic.FLAG, Flag.BLUE, 4.0)])
    assert sink.keys[-1] == "care.alert.blue_flag"


@pytest.mark.parametrize(("where", "side"), [
    (Alongside.LEFT, Side.LEFT), (Alongside.RIGHT, Side.RIGHT), (Alongside.BOTH, Side.BOTH)])
def test_a_car_alongside_alerts_on_its_side_even_as_the_first_reading(where, side):
    rules, sink = make()
    feed(rules, (Topic.CAR_ALONGSIDE, where, 1.0))

    assert [(alert.text_key, alert.side, alert.at) for alert in sink.alerts] == [("care.alert.car_alongside", side, 1.0)]
    assert sink.alerts[0].expires_at == pytest.approx(1.5)  # the longest sound before it ends in time


def test_a_car_that_stays_alongside_repeats_every_second_and_a_half_until_it_is_gone():
    rules, sink = make()
    feed(rules, (Topic.CAR_ALONGSIDE, Alongside.LEFT, 1.0))
    for now in (2.4, 2.5, 3.9, 4.0):
        tick(rules, now)
    feed(rules, (Topic.CAR_ALONGSIDE, Alongside.NONE, 4.5))
    tick(rules, 6.0)

    assert [alert.at for alert in sink.alerts] == [1.0, 2.5, 4.0]
    assert {alert.side for alert in sink.alerts} == {Side.LEFT}
    assert sink.ended == [Topic.CAR_ALONGSIDE]


def test_when_the_sides_change_it_alerts_at_once_with_the_sides_of_now():
    rules, sink = make()
    feed(rules, (Topic.CAR_ALONGSIDE, Alongside.LEFT, 1.0), (Topic.CAR_ALONGSIDE, Alongside.BOTH, 1.4),
         (Topic.CAR_ALONGSIDE, Alongside.RIGHT, 2.0))
    tick(rules, 3.4)
    tick(rules, 3.5)

    assert [(alert.side, alert.at) for alert in sink.alerts] == [
        (Side.LEFT, 1.0), (Side.BOTH, 1.4), (Side.RIGHT, 2.0), (Side.RIGHT, 3.5)]


def test_a_car_alongside_that_is_muted_stays_silent_and_comes_back_once_switched_on():
    rules, sink = make(AlertSwitches(muted=frozenset({"car_alongside"})))
    feed(rules, (Topic.CAR_ALONGSIDE, Alongside.LEFT, 1.0))
    tick(rules, 3.0)
    assert sink.alerts == []
    rules.switch(AlertSwitches())
    tick(rules, 4.5)

    assert sink.keys == ["care.alert.car_alongside"]


def test_a_pause_or_a_new_session_ends_the_car_alongside():
    rules, sink = make()
    rules.heard(1.0)
    feed(rules, (Topic.CAR_ALONGSIDE, Alongside.LEFT, 1.0))
    rules.tick(3.0)
    feed(rules, (Topic.CAR_ALONGSIDE, Alongside.LEFT, 5.0), (Topic.SESSION_RESET, None, 5.1))
    tick(rules, 7.0)

    assert [alert.at for alert in sink.alerts] == [1.0, 5.0]
    assert sink.ended == [Topic.CAR_ALONGSIDE] * 2


def test_a_car_alongside_repeats_as_often_as_the_driver_chose_or_never():
    for repeat, expected in ((0, [1.0]), (3.0, [1.0, 4.0, 7.0])):
        rules, sink = make(AlertSwitches(car_alongside_repeat=repeat))
        feed(rules, (Topic.CAR_ALONGSIDE, Alongside.LEFT, 1.0))
        for now in range(2, 9):
            tick(rules, float(now))
        assert [alert.at for alert in sink.alerts] == expected


def break_suggested(rules: AlertRules, at: float = 1.0) -> None:
    rules.heard(at)
    rules.announce("break_reminder", Topic.BREAK_REMINDER, at)


def test_a_break_reminder_leaves_the_screen_as_soon_as_the_driver_is_driving():
    rules, sink = make()
    break_suggested(rules)
    feed(rules, (Topic.DRIVING, False, 2.0))
    assert sink.ended == []
    feed(rules, (Topic.DRIVING, True, 3.0), (Topic.DRIVING, True, 3.1))

    assert sink.ended == [Topic.BREAK_REMINDER]


def test_a_break_reminder_stays_when_the_game_goes_quiet_or_another_session_begins():
    rules, sink = make()
    break_suggested(rules)
    rules.tick(5.0)
    feed(rules, (Topic.SESSION_RESET, None, 6.0))
    assert sink.ended == []
    feed(rules, (Topic.DRIVING, True, 7.0))

    assert sink.ended == [Topic.BREAK_REMINDER]


def test_every_topic_a_game_tells_has_a_rule():
    rules, sink = make()
    for topic in Topic:
        if topic is not Topic.BREAK_REMINDER:
            feed(rules, (topic, None, 1.0))


def test_alerts_left_open_by_a_session_end_in_the_order_they_came():
    rules, sink = make()
    came = [Topic.PIT_SPEED_MARGIN_KMH, Topic.FLAG, Topic.CAR_ALONGSIDE, Topic.SAFETY_CAR, Topic.START_LIGHTS]
    for topic in came:
        rules.announce("blue_flag", topic, 1.0)
    feed(rules, (Topic.SESSION_RESET, None, 2.0))

    assert sink.ended == came
