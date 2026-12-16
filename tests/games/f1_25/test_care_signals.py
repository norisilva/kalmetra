import struct

import pytest

from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.care.domain.alerts import Alongside, Flag, OvertakeAid, SafetyCar, Signal, Topic
from kalmetra.games.f1_25.care_signals import F125SignalTranslator
from kalmetra.games.f1_25.packets import (
    PacketCarStatusData,
    PacketCarTelemetry2Data,
    PacketCarTelemetryData,
    PacketEventData,
    PacketHeader,
    PacketLapData,
    PacketMotionData,
    PacketSessionData,
)
from tests.care.fakes import RecordingSink
from tests.games.f1_25.packets_2026 import CAR_TELEMETRY, CARS, HEADER, LAP_DATA

CAR_STATUS = struct.Struct("<BBBBBfffHHBBHBBBbfffBffffB")
CAR_TELEMETRY_BYTES = CAR_TELEMETRY.size
SESSION_BODY = 897
SESSION_UID = 0xBC66
MOTION, LAP, STATUS, TELEMETRY, SESSION, EVENT, TELEMETRY_2 = 0, 2, 7, 6, 1, 3, 16
RACE, ONE_SHOT_QUALIFYING, ONE_SHOT_SHOOTOUT, TIME_TRIAL = 15, 9, 14, 18
F1_26, GENERIC = 13, 3


def packet(packet_id: int, body: bytes, player: int = 0, uid: int = SESSION_UID, frame: int = 100,
           packet_format: int = 2026) -> bytes:
    return HEADER.pack(packet_format, 26, 1, 0, 1, packet_id, uid, 0.0, frame, frame, player, 255) + body


def session(formula: int = F1_26, pit_limit: int = 80, safety_car: int = 0, kind: int = RACE, **header) -> bytes:
    body = bytearray(SESSION_BODY)
    body[6], body[8], body[13], body[124] = kind, formula, pit_limit, safety_car
    return packet(SESSION, bytes(body), **header)


def lap_data(pit_status=0, invalid=False, corner_cuts=0, drive_through=0, stop_go=0, player=0, racing=(), drivers=None,
             **header) -> bytes:
    """`racing`: the other cars on the track. `drivers`: (pit status, driver status, result status) of any car."""
    items = []
    for index in range(CARS):
        item = bytearray(LAP_DATA.size)
        # pit status, pit stops, sector, invalid, penalty s, warnings, corner cuts, drive through, stop go
        mine = (pit_status, 0, 0, int(invalid), 0, 0, corner_cuts, drive_through, stop_go)
        item[34:43] = bytes(mine if index == player else (2, 0, 0, 1, 0, 0, 9, 9, 9))  # the others' are not the driver's
        if index == player or index in racing:
            item[34], item[44], item[45] = pit_status if index == player else 0, 4, 2  # on track, active
        if index in (drivers or {}):
            item[34], item[44], item[45] = drivers[index]
        items.append(bytes(item))
    return packet(LAP, b"".join(items) + b"\xff\xff", player=player, **header)


def motion(others: dict[int, tuple[float, float]] | None = None, player: int = 0, **header) -> bytes:
    """`others`: for each car, how far to the driver's right and ahead it is. The driver points along the Z axis."""
    items = []
    for index in range(CARS):
        item = bytearray(54)
        if index == player:
            struct.pack_into("<3f", item, 0, 100.0, 5.0, 200.0)
        elif index in (others or {}):
            right, ahead = others[index]
            struct.pack_into("<3f", item, 0, 100.0 - right, 5.0, 200.0 + ahead)
        struct.pack_into("<6h", item, 24, 0, 0, 32767, -32767, 0, 0)
        items.append(bytes(item))
    return packet(MOTION, b"".join(items), player=player, **header)


def status(flag=0, limiter=False, drs_allowed=False, player=0, **header) -> bytes:
    items = []
    for index in range(CARS):
        item = bytearray(CAR_STATUS.size)
        if index == player:
            item[4], item[22], item[28:29] = int(limiter), int(drs_allowed), struct.pack("<b", flag)
        else:
            item[4], item[22], item[28:29] = 1, 1, struct.pack("<b", 3)
        items.append(bytes(item))
    return packet(STATUS, b"".join(items), player=player, **header)


def telemetry(speed: int, player: int = 0, **header) -> bytes:
    items = []
    for index in range(CARS):
        item = bytearray(CAR_TELEMETRY_BYTES)
        struct.pack_into("<H", item, 0, speed if index == player else 300)
        items.append(bytes(item))
    return packet(TELEMETRY, b"".join(items) + bytes(3), player=player, **header)


def overtake(active: bool, player: int = 0, **header) -> bytes:
    items = []
    for index in range(CARS):
        item = bytearray(10)
        item[5] = int(active) if index == player else 1
        items.append(bytes(item))
    return packet(TELEMETRY_2, b"".join(items), player=player, **header)


def event(code: str, details: bytes = b"", **header) -> bytes:
    return packet(EVENT, code.encode() + details.ljust(12, b"\0"), **header)


def started(translator: F125SignalTranslator, formula: int = F1_26, pit_limit: int = 80, kind: int = RACE) -> F125SignalTranslator:
    """Two session packets first, which the game sends zeroed, then the real one."""
    for _ in range(2):
        translator.signals_of(0.0, session(formula=0, pit_limit=0))
    translator.signals_of(0.0, session(formula=formula, pit_limit=pit_limit, kind=kind))
    return translator


def values(signals: list[Signal]) -> dict[Topic, object]:
    return {signal.topic: signal.value for signal in signals}


def read(reader: type, raw: bytes):
    return reader(PacketHeader(raw[: PacketHeader.PACKET_LEN]), raw[PacketHeader.PACKET_LEN:])


def test_the_builders_agree_with_the_reader_of_the_game_packets():
    """The translator reads bytes by position: these packets have to be the ones the game sends."""
    read_session = read(PacketSessionData, session(safety_car=2, pit_limit=60))
    assert (read_session.m_safetyCarStatus.value, read_session.m_pitSpeedLimit) == (2, 60)
    lap = read(PacketLapData, lap_data(pit_status=2, invalid=True, corner_cuts=3, drive_through=1, stop_go=2, player=7))
    car = lap.m_lapData[7]
    assert (car.m_pitStatus.value, car.m_currentLapInvalid, car.m_cornerCuttingWarnings) == (2, True, 3)
    assert (car.m_numUnservedDriveThroughPens, car.m_numUnservedStopGoPens) == (1, 2)
    car = read(PacketCarStatusData, status(flag=2, limiter=True, drs_allowed=True, player=7)).m_carStatusData[7]
    assert (car.m_vehicleFiaFlags.value, bool(car.m_pitLimiterStatus), bool(car.m_drsAllowed)) == (2, True, True)
    assert read(PacketCarTelemetryData, telemetry(speed=85, player=7)).m_carTelemetryData[7].m_speed == 85
    assert not read(PacketCarTelemetry2Data, overtake(False, player=7)).m_carTelemetry2Data[7].m_overtakeActive
    assert read(PacketEventData, event("STLG", b"\x03")).mEventDetails.numLights == 3
    car = read(PacketMotionData, motion({3: (2.5, -1.0)}, player=7)).m_carMotionData[3]
    assert (car.m_worldPositionX, car.m_worldPositionY, car.m_worldPositionZ) == (97.5, 5.0, 199.0)
    assert (car.m_worldForwardDirZ, car.m_worldRightDirX) == (32767, -32767)
    lap = read(PacketLapData, lap_data(player=7, drivers={3: (1, 3, 4)})).m_lapData[3]
    assert (lap.m_pitStatus.value, lap.m_driverStatus.value, lap.m_resultStatus.value) == (1, 3, 4)
    assert read(PacketSessionData, session(kind=TIME_TRIAL)).m_sessionType.value == TIME_TRIAL


@pytest.mark.parametrize("raw", [b"", b"\x01\x02\x03", packet(LAP, b"", packet_format=2025), packet(0, b"\0" * 10),
                                 packet(4, b"\0" * 10)])
def test_what_is_not_for_alerts_does_not_even_show_the_game_running(raw):
    assert F125SignalTranslator().signals_of(1.0, raw) is None


def test_the_first_two_session_packets_are_ignored_because_the_game_sends_them_zeroed():
    translator = F125SignalTranslator()

    assert translator.signals_of(1.0, session(safety_car=0)) == []
    assert translator.signals_of(1.0, session(safety_car=0)) == []
    assert values(translator.signals_of(1.0, session(safety_car=1))) == {Topic.SAFETY_CAR: SafetyCar.FULL}


def test_nothing_for_a_spectator():
    translator = F125SignalTranslator()

    assert translator.signals_of(1.0, lap_data(player=255)) == []


def test_a_driver_who_becomes_a_spectator_leaves_nothing_of_the_car_behind():
    translator = started(F125SignalTranslator())
    translator.signals_of(1.0, lap_data(pit_status=1))

    assert [signal.topic for signal in translator.signals_of(2.0, lap_data(player=255))] == [Topic.SESSION_RESET]
    assert translator.signals_of(3.0, lap_data(player=255)) == []
    assert values(translator.signals_of(4.0, lap_data(pit_status=0)))[Topic.IN_PIT_LANE] is False


def test_lap_data_gives_the_state_of_the_drivers_car_and_nothing_of_the_others():
    translator = started(F125SignalTranslator())

    signals = translator.signals_of(2.0, lap_data(pit_status=1, invalid=True, corner_cuts=2, drive_through=1, stop_go=1))

    assert values(signals) == {Topic.DRIVING: True, Topic.IN_PIT_LANE: True, Topic.PENDING_PENALTIES: 2,
                               Topic.TRACK_LIMIT_WARNINGS: 2, Topic.LAP_INVALID: True}
    assert all(signal.at == 2.0 for signal in signals)


def test_the_driver_is_found_by_the_player_car_index():
    translator = started(F125SignalTranslator())

    signals = translator.signals_of(2.0, lap_data(pit_status=0, invalid=True, player=7))

    assert values(signals)[Topic.LAP_INVALID] is True
    assert values(signals)[Topic.IN_PIT_LANE] is False


def test_a_state_comes_with_every_packet_because_only_the_rules_remember_the_last_one():
    translator = started(F125SignalTranslator())

    for at in (1.0, 2.0):
        assert values(translator.signals_of(at, lap_data(invalid=False)))[Topic.LAP_INVALID] is False


def test_car_status_gives_flag_and_limiter_of_the_drivers_car():
    translator = started(F125SignalTranslator())

    signals = translator.signals_of(1.0, status(flag=2, limiter=True))

    assert values(signals) == {Topic.FLAG: Flag.BLUE, Topic.PIT_LIMITER: True}


def test_a_flag_or_a_safety_car_the_game_does_not_know_is_told_as_unknown():
    translator = started(F125SignalTranslator())

    assert values(translator.signals_of(1.0, status(flag=-1)))[Topic.FLAG] is None
    assert values(translator.signals_of(1.0, session(safety_car=9))) == {Topic.SAFETY_CAR: None}


def test_the_2026_car_takes_the_overtake_aid_from_its_own_packet_and_ignores_the_wing_flag():
    translator = started(F125SignalTranslator(), formula=F1_26)

    assert Topic.OVERTAKE_AID not in values(translator.signals_of(1.0, status(drs_allowed=True)))
    assert values(translator.signals_of(2.0, overtake(True))) == {Topic.OVERTAKE_AID: OvertakeAid.ENERGY}
    assert values(translator.signals_of(3.0, overtake(False))) == {Topic.OVERTAKE_AID: OvertakeAid.NONE}


def test_the_generic_car_takes_the_wing_from_car_status_and_ignores_the_energy_packet():
    translator = started(F125SignalTranslator(), formula=GENERIC)

    assert translator.signals_of(1.0, overtake(True)) == []
    assert values(translator.signals_of(2.0, status(drs_allowed=True)))[Topic.OVERTAKE_AID] is OvertakeAid.WING


def test_no_overtake_aid_before_the_session_says_what_car_it_is():
    translator = F125SignalTranslator()

    assert translator.signals_of(1.0, overtake(True)) == []


def test_speed_over_the_pit_limit_is_the_margin_while_in_the_pit_lane_and_none_after():
    translator = started(F125SignalTranslator(), pit_limit=80)
    translator.signals_of(1.0, lap_data(pit_status=2))

    assert values(translator.signals_of(2.0, telemetry(speed=85))) == {Topic.PIT_SPEED_MARGIN_KMH: 5}
    translator.signals_of(4.0, lap_data(pit_status=0))
    assert values(translator.signals_of(5.0, telemetry(speed=120))) == {Topic.PIT_SPEED_MARGIN_KMH: None}


def test_session_packet_gives_the_safety_car():
    translator = started(F125SignalTranslator())

    assert values(translator.signals_of(1.0, session(safety_car=2))) == {Topic.SAFETY_CAR: SafetyCar.VIRTUAL}


@pytest.mark.parametrize(("code", "details", "expected"), [
    ("STLG", b"\x03", Signal(Topic.START_LIGHTS, 3, 5.0)),
    ("LGOT", b"", Signal(Topic.LIGHTS_OUT, None, 5.0)),
    ("RDFL", b"", Signal(Topic.RED_FLAG, None, 5.0)),
    ("FLBK", b"", Signal(Topic.SESSION_RESET, None, 5.0)),
])
def test_events_become_moments(code, details, expected):
    assert started(F125SignalTranslator()).signals_of(5.0, event(code, details)) == [expected]


def test_a_button_press_does_not_show_the_game_running_because_it_also_comes_while_paused():
    assert started(F125SignalTranslator()).signals_of(5.0, event("BUTN")) is None


def test_a_moment_comes_every_time():
    translator = started(F125SignalTranslator())

    assert translator.signals_of(1.0, event("RDFL")) and translator.signals_of(2.0, event("RDFL"))


def test_a_new_session_resets_and_what_was_known_comes_again():
    translator = started(F125SignalTranslator())
    translator.signals_of(1.0, lap_data(invalid=True))

    signals = translator.signals_of(2.0, lap_data(invalid=True, uid=SESSION_UID + 1))

    assert signals[0].topic is Topic.SESSION_RESET
    assert values(signals)[Topic.LAP_INVALID] is True


def test_the_frame_going_far_back_is_a_flashback_but_a_late_packet_is_not():
    translator = started(F125SignalTranslator())
    translator.signals_of(1.0, lap_data(invalid=True, frame=1000))

    assert Topic.SESSION_RESET not in values(translator.signals_of(2.0, lap_data(invalid=True, frame=990)))
    signals = translator.signals_of(3.0, lap_data(invalid=True, frame=400))

    assert signals[0].topic is Topic.SESSION_RESET
    assert values(signals)[Topic.LAP_INVALID] is True


def test_the_session_packets_of_a_new_session_are_ignored_again_because_they_come_zeroed():
    translator = started(F125SignalTranslator())

    assert translator.signals_of(1.0, session(safety_car=1, uid=SESSION_UID + 1)) == [
        Signal(Topic.SESSION_RESET, None, 1.0)]


def test_a_flashback_keeps_what_the_session_told_so_the_pit_margin_is_never_made_up():
    translator = started(F125SignalTranslator(), pit_limit=80)
    translator.signals_of(1.0, lap_data(pit_status=2, frame=1000))
    translator.signals_of(2.0, telemetry(speed=70, frame=1000))

    translator.signals_of(3.0, lap_data(pit_status=2, frame=100))
    signals = translator.signals_of(4.0, telemetry(speed=70, frame=100))

    assert values(signals) == {Topic.PIT_SPEED_MARGIN_KMH: -10}


def test_no_pit_margin_before_the_session_gave_the_pit_limit():
    translator = F125SignalTranslator()
    translator.signals_of(1.0, lap_data(pit_status=2))

    assert Topic.PIT_SPEED_MARGIN_KMH not in values(translator.signals_of(2.0, telemetry(speed=70)))


def test_every_packet_is_read_at_the_drivers_car_whatever_its_index():
    translator = started(F125SignalTranslator(), pit_limit=80)
    translator.signals_of(1.0, lap_data(pit_status=2, player=21))

    assert values(translator.signals_of(2.0, telemetry(speed=85, player=21))) == {Topic.PIT_SPEED_MARGIN_KMH: 5}
    assert values(translator.signals_of(3.0, status(flag=2, player=21))) == {Topic.FLAG: Flag.BLUE,
                                                                             Topic.PIT_LIMITER: False}
    assert values(translator.signals_of(4.0, overtake(False, player=21))) == {Topic.OVERTAKE_AID: OvertakeAid.NONE}


def test_exactly_at_the_pit_limit_is_not_over_it():
    translator = started(F125SignalTranslator(), pit_limit=80)
    translator.signals_of(1.0, lap_data(pit_status=2))

    assert values(translator.signals_of(2.0, telemetry(speed=80))) == {Topic.PIT_SPEED_MARGIN_KMH: 0}


@pytest.mark.parametrize("whole", [session(), lap_data(), status(), telemetry(80), overtake(True), event("STLG", b"\x03"),
                                   motion()])
def test_a_packet_cut_short_is_ignored(whole):
    translator = started(F125SignalTranslator())

    assert translator.signals_of(1.0, whole[:32]) is None


def test_a_flashback_told_by_the_event_and_by_the_frame_resets_once():
    translator = started(F125SignalTranslator())
    translator.signals_of(1.0, lap_data(frame=1000))

    resets = [signal for raw in (event("FLBK", frame=1000), lap_data(frame=400))
              for signal in translator.signals_of(2.0, raw) if signal.topic is Topic.SESSION_RESET]

    assert len(resets) == 1


def test_the_first_change_after_a_pause_still_raises_its_alert():
    sink, now = RecordingSink(), [0.0]
    announcer = AlertAnnouncer(started(F125SignalTranslator()), AlertRules(sink), clock=lambda: now[0])
    announcer.handle(0.0, status(flag=0))
    now[0] = 5.0
    announcer.tick()

    announcer.handle(5.1, status(flag=0))
    announcer.handle(5.2, status(flag=2))

    assert sink.keys == ["care.alert.blue_flag"]


def test_after_a_flashback_the_pit_margin_waits_for_the_packet_that_says_where_the_car_is():
    translator = started(F125SignalTranslator(), pit_limit=80)
    translator.signals_of(1.0, lap_data(pit_status=2))
    translator.signals_of(2.0, event("FLBK"))

    assert translator.signals_of(3.0, telemetry(speed=85)) == []
    translator.signals_of(4.0, lap_data(pit_status=2))
    assert values(translator.signals_of(5.0, telemetry(speed=85))) == {Topic.PIT_SPEED_MARGIN_KMH: 5}


BESIDE = {3: (2.5, 0.0)}


def alongside(translator: F125SignalTranslator, others=None, seconds: float = 0.5, start: float = 10.0,
              player: int = 0) -> object:
    """What the translator tells after the cars stay there for a while."""
    told = None
    for i in range(round(seconds * 60)):
        signals = translator.signals_of(start + i / 60, motion(others, player=player))
        told = values(signals).get(Topic.CAR_ALONGSIDE, "nothing told")
    return told


def racing(kind: int = RACE, **cars) -> F125SignalTranslator:
    translator = started(F125SignalTranslator(), kind=kind)
    translator.signals_of(1.0, lap_data(**{"racing": (3, 4), **cars}))
    return translator


@pytest.mark.parametrize(("others", "side"), [
    ({3: (-2.5, 1.0)}, Alongside.LEFT), ({3: (2.5, 1.0)}, Alongside.RIGHT),
    ({3: (-2.5, 1.0), 4: (2.5, 0.0)}, Alongside.BOTH), ({3: (0.0, 12.0)}, Alongside.NONE),
])
def test_a_car_next_to_the_driver_is_told_with_its_side(others, side):
    assert alongside(racing(), others) is side


def test_the_driver_is_never_next_to_the_own_car_whatever_its_index():
    assert alongside(racing(player=7), {}, player=7) is Alongside.NONE
    assert alongside(racing(player=7), BESIDE, player=7) is Alongside.RIGHT


@pytest.mark.parametrize("other", [
    (1, 4, 2), (2, 4, 2),  # going through the pits, stopped there
    (0, 0, 2),  # in the garage
    (0, 4, 0), (0, 4, 1), (0, 4, 3), (0, 4, 7),  # not a car, not racing, finished, retired
])
def test_a_car_that_is_not_racing_on_the_track_does_not_count(other):
    assert alongside(racing(drivers={3: other}), BESIDE) is Alongside.NONE


@pytest.mark.parametrize("own", [(1, 4, 2), (2, 4, 2), (0, 0, 2), (0, 4, 3), (0, 4, 7)])
def test_nothing_is_next_to_a_driver_who_is_not_on_the_track(own):
    assert alongside(racing(drivers={0: own}), BESIDE) is Alongside.NONE


def test_driving_into_the_pits_ends_it_at_once():
    translator = racing()
    alongside(translator, BESIDE)
    translator.signals_of(10.5, lap_data(racing=(3,), pit_status=1))
    assert values(translator.signals_of(10.5, motion(BESIDE)))[Topic.CAR_ALONGSIDE] is Alongside.NONE

    translator.signals_of(10.6, lap_data(racing=(3,)))  # what was next to the car before the pits does not count
    assert values(translator.signals_of(10.6, motion(BESIDE)))[Topic.CAR_ALONGSIDE] is Alongside.NONE


@pytest.mark.parametrize("kind", [TIME_TRIAL, ONE_SHOT_QUALIFYING, ONE_SHOT_SHOOTOUT])
def test_the_ghosts_of_a_session_where_each_car_runs_alone_do_not_count(kind):
    assert alongside(racing(kind=kind), BESIDE) is Alongside.NONE


def test_a_car_without_a_position_does_not_count():
    """The game sends zeros for it: here the driver is next to the origin of the map."""
    translator = racing()
    raw = bytearray(motion())
    struct.pack_into("<3f", raw, HEADER.size, 2.5, 0.0, 0.0)
    for i in range(30):
        told = values(translator.signals_of(10.0 + i / 60, bytes(raw)))

    assert told[Topic.CAR_ALONGSIDE] is Alongside.NONE


def test_nothing_is_told_before_the_game_says_what_session_it_is_and_who_is_racing():
    without_session = F125SignalTranslator()
    without_session.signals_of(1.0, lap_data(racing=(3,)))

    assert without_session.signals_of(2.0, motion(BESIDE)) == []
    assert started(F125SignalTranslator()).signals_of(2.0, motion(BESIDE)) == []


def test_after_a_flashback_the_car_alongside_waits_for_the_new_positions():
    translator = racing()
    alongside(translator, BESIDE)
    translator.signals_of(10.5, event("FLBK"))  # at once: after a longer gap it starts over by itself

    assert translator.signals_of(10.52, motion(BESIDE)) == []
    translator.signals_of(10.53, lap_data(racing=(3,)))
    assert values(translator.signals_of(10.53, motion(BESIDE))) == {Topic.CAR_ALONGSIDE: Alongside.NONE}


@pytest.mark.parametrize(("own", "driving"), [
    ((0, 1, 2), True), ((0, 4, 2), True), ((1, 2, 2), True), ((2, 4, 2), True),  # the pit stop is part of the drive
    ((0, 0, 2), False), ((1, 0, 2), False),  # in the garage
    ((0, 4, 3), False), ((0, 4, 7), False),  # finished, retired, and the car is standing
])
def test_whether_the_driver_is_driving(own, driving):
    signals = started(F125SignalTranslator()).signals_of(1.0, lap_data(drivers={0: own}))

    assert values(signals)[Topic.DRIVING] is driving


@pytest.mark.parametrize("result", [3, 7])
def test_after_the_finish_the_drive_goes_on_until_the_car_stops(result):
    translator = started(F125SignalTranslator())
    over = lap_data(drivers={0: (0, 4, result)})
    told = []
    for speed in (310, 80, 0):
        translator.signals_of(1.0, telemetry(speed=speed))
        told.append(values(translator.signals_of(1.0, over))[Topic.DRIVING])

    assert told == [True, True, False]


def test_in_the_garage_nobody_drives_whatever_the_speed_says():
    translator = started(F125SignalTranslator())
    translator.signals_of(1.0, telemetry(speed=90))

    assert values(translator.signals_of(1.0, lap_data(drivers={0: (1, 0, 2)})))[Topic.DRIVING] is False
