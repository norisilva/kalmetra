import struct
from enum import IntEnum

from kalmetra.care.domain.alerts import Alongside, Flag, OvertakeAid, SafetyCar, Signal, Topic
from kalmetra.care.domain.proximity import AlongsideWatch, OwnCar
from kalmetra.games.f1_25.fields import PACKET_FORMAT
from kalmetra.games.f1_25.packets import (
    CarMotionData,
    CarStatusData,
    CarTelemetry2Data,
    CarTelemetryData,
    LapData,
    PacketHeader,
)

_HEADER = struct.Struct("<HxxxxBQxxxxIxxxxB")  # format, packet id, session UID, frame, player car
_HEADER_BYTES = PacketHeader.PACKET_LEN
_FLASHBACK_FRAMES = 30  # a late packet is a few frames behind; a flashback goes back seconds

_MOTION, _SESSION, _LAP_DATA, _EVENT, _CAR_TELEMETRY, _CAR_STATUS, _CAR_TELEMETRY_2 = 0, 1, 2, 3, 6, 7, 16
_ZEROED_SESSION_PACKETS = 2  # measured: the game sends the first two of every session without values
_MAX_CARS = 24  # cs_maxNumCarsInUDPData in the 2026 format

# Byte positions in the body of a packet, or in the part of one car, from the structures in EA's 2026 document.
_MOTION_CAR_BYTES = CarMotionData.PACKET_LEN_2026
_MOTION_POSITION = struct.Struct("<3f")
_MOTION_DIRECTIONS = struct.Struct("<6h")  # forward, then right
_MOTION_DIRECTIONS_AT = 24
_MOTION_DIRECTION_ONE = 32767

_SESSION_TYPE = 6
_SESSION_FORMULA = 8
_SESSION_PIT_LIMIT = 13
_SESSION_SAFETY_CAR = 124

_LAP_CAR_BYTES = LapData.PACKET_LEN_24
_LAP_PIT_STATUS = 34
_LAP_INVALID = 37
_LAP_CORNER_CUTS = 40
_LAP_DRIVE_THROUGH = 41
_LAP_STOP_GO = 42
_LAP_DRIVER_STATUS = 44
_LAP_RESULT_STATUS = 45

_TELEMETRY_CAR_BYTES = CarTelemetryData.PACKET_LEN_2026

_STATUS_CAR_BYTES = CarStatusData.PACKET_LEN_26
_STATUS_PIT_LIMITER = 4
_STATUS_DRS_ALLOWED = 22
_STATUS_FLAG = 28

_TELEMETRY_2_CAR_BYTES = CarTelemetry2Data.PACKET_LEN
_TELEMETRY_2_OVERTAKE_ACTIVE = 5

_EVENT_CODE_BYTES = 4
_EVENT_START_LIGHTS = 4
_EVENTS = frozenset({b"STLG", b"LGOT", b"RDFL", b"FLBK"})  # button presses also come while the game is paused

# Shorter than this, the packet was cut on the way. Packets not listed have nothing for the alerts.
_SMALLEST = {
    _MOTION: _HEADER_BYTES + _MAX_CARS * _MOTION_CAR_BYTES,
    _SESSION: _HEADER_BYTES + _SESSION_SAFETY_CAR + 1,
    _LAP_DATA: _HEADER_BYTES + _MAX_CARS * _LAP_CAR_BYTES,
    _EVENT: _HEADER_BYTES + _EVENT_START_LIGHTS + 1,
    _CAR_TELEMETRY: _HEADER_BYTES + _MAX_CARS * _TELEMETRY_CAR_BYTES,
    _CAR_STATUS: _HEADER_BYTES + _MAX_CARS * _STATUS_CAR_BYTES,
    _CAR_TELEMETRY_2: _HEADER_BYTES + _MAX_CARS * _TELEMETRY_2_CAR_BYTES,
}

_F1_26_CAR, _GENERIC_CAR = 13, 3
_IN_GARAGE = 0
_STANDING_KMH = 5  # at the finish the car still runs at full speed, and online it drives on for a while
_ACTIVE = 2
# One-shot qualifying, one-shot sprint shootout, time trial: each car runs alone and the others are ghosts.
_SESSIONS_OF_GHOSTS = frozenset({9, 14, 18})


def _known(values: type[IntEnum], value: int) -> IntEnum | None:
    try:
        return values(value)
    except ValueError:
        return None


def _event_code(packet: bytes) -> bytes:
    return packet[_HEADER_BYTES:_HEADER_BYTES + _EVENT_CODE_BYTES]


def _in_garage(packet: bytes, car: int) -> bool:
    return packet[_HEADER_BYTES + car * _LAP_CAR_BYTES + _LAP_DRIVER_STATUS] == _IN_GARAGE


def _is_racing(packet: bytes, car: int) -> bool:
    return packet[_HEADER_BYTES + car * _LAP_CAR_BYTES + _LAP_RESULT_STATUS] == _ACTIVE


def _on_track(packet: bytes, car: int) -> bool:
    in_pits = packet[_HEADER_BYTES + car * _LAP_CAR_BYTES + _LAP_PIT_STATUS] != 0
    return _is_racing(packet, car) and not in_pits and not _in_garage(packet, car)


class F125SignalTranslator:
    """Reads only the driver's car, straight from its bytes. Of the others, only where they are."""

    def __init__(self) -> None:
        self._session_uid: int | None = None
        self._frame = 0
        self._session_packets = 0
        self._has_car = False
        self._alongside = AlongsideWatch()
        self._forget_session()
        self._forget_place()
        self._readers = {
            _MOTION: self._alongside_state,
            _SESSION: self._session_state,
            _LAP_DATA: self._lap_state,
            _CAR_TELEMETRY: self._pit_speed_state,
            _CAR_STATUS: self._status_state,
            _CAR_TELEMETRY_2: self._energy_state,
        }

    def _forget_session(self) -> None:
        self._formula: int | None = None
        self._pit_limit: int | None = None
        self._session_type: int | None = None

    def _forget_place(self) -> None:
        self._speed = 0
        self._in_pit_lane: bool | None = None  # unknown until the lap data says where the car is
        self._cars_around: list[int] | None = None  # those that can be next to the driver; none out of the track
        self._alongside.forget()

    def signals_of(self, received_at: float, packet: bytes) -> list[Signal] | None:
        if len(packet) < _HEADER_BYTES:
            return None
        packet_format, packet_id, session_uid, frame, player = _HEADER.unpack_from(packet)
        smallest = _SMALLEST.get(packet_id)
        if smallest is None or len(packet) < smallest or packet_format != PACKET_FORMAT or session_uid == 0:
            return None
        if packet_id == _EVENT and _event_code(packet) not in _EVENTS:
            return None
        has_car = player < _MAX_CARS  # a spectator has none: the game sends 255
        signals = self._reset_if_needed(received_at, session_uid, frame, has_car)
        if packet_id == _SESSION:
            self._session_packets += 1
            if self._session_packets <= _ZEROED_SESSION_PACKETS:
                return signals
        if packet_id == _EVENT:
            signals += self._event(received_at, packet)
        elif has_car:
            state = self._readers[packet_id](received_at, packet, player)
            signals += [Signal(topic, value, received_at) for topic, value in state.items()]
        return signals

    def _reset_if_needed(self, at: float, session_uid: int, frame: int, has_car: bool) -> list[Signal]:
        had_session = self._session_uid is not None
        new_session = session_uid != self._session_uid
        flashback = had_session and not new_session and frame < self._frame - _FLASHBACK_FRAMES
        lost_car = self._has_car and not has_car
        self._has_car = has_car
        if new_session:
            self._session_uid, self._session_packets = session_uid, 0
            self._forget_session()
        if new_session or flashback or lost_car:
            self._forget_place()  # a flashback keeps the pit limit and the car: those do not change
            self._frame = frame
        else:
            self._frame = max(self._frame, frame)
        return [Signal(Topic.SESSION_RESET, None, at)] if (new_session and had_session) or flashback or lost_car else []

    def _event(self, at: float, packet: bytes) -> list[Signal]:
        code = _event_code(packet)
        if code == b"STLG":
            return [Signal(Topic.START_LIGHTS, packet[_HEADER_BYTES + _EVENT_START_LIGHTS], at)]
        if code == b"LGOT":
            return [Signal(Topic.LIGHTS_OUT, None, at)]
        if code == b"RDFL":
            return [Signal(Topic.RED_FLAG, None, at)]
        self._forget_place()
        self._frame = 0  # the frame goes back on the next packets: this event already told it
        return [Signal(Topic.SESSION_RESET, None, at)]

    def _session_state(self, at: float, packet: bytes, player: int) -> dict[Topic, object]:
        body = memoryview(packet)[_HEADER_BYTES:]
        self._session_type = body[_SESSION_TYPE]
        self._formula, self._pit_limit = body[_SESSION_FORMULA], body[_SESSION_PIT_LIMIT]
        return {Topic.SAFETY_CAR: _known(SafetyCar, body[_SESSION_SAFETY_CAR])}

    def _lap_state(self, at: float, packet: bytes, player: int) -> dict[Topic, object]:
        start = _HEADER_BYTES + player * _LAP_CAR_BYTES
        car = memoryview(packet)[start:start + _LAP_CAR_BYTES]
        self._in_pit_lane = car[_LAP_PIT_STATUS] != 0
        self._cars_around = [other for other in range(_MAX_CARS) if other != player and _on_track(packet, other)
                             ] if _on_track(packet, player) else []
        return {
            Topic.DRIVING: not _in_garage(packet, player) and (_is_racing(packet, player)
                                                                or self._speed > _STANDING_KMH),
            Topic.IN_PIT_LANE: self._in_pit_lane,
            Topic.PENDING_PENALTIES: car[_LAP_DRIVE_THROUGH] + car[_LAP_STOP_GO],
            Topic.TRACK_LIMIT_WARNINGS: car[_LAP_CORNER_CUTS],
            Topic.LAP_INVALID: bool(car[_LAP_INVALID]),
        }

    def _status_state(self, at: float, packet: bytes, player: int) -> dict[Topic, object]:
        start = _HEADER_BYTES + player * _STATUS_CAR_BYTES
        car = memoryview(packet)[start:start + _STATUS_CAR_BYTES]
        state: dict[Topic, object] = {Topic.PIT_LIMITER: bool(car[_STATUS_PIT_LIMITER]),
                                      Topic.FLAG: _known(Flag, struct.unpack_from("<b", car, _STATUS_FLAG)[0])}
        if self._formula == _GENERIC_CAR:
            state[Topic.OVERTAKE_AID] = OvertakeAid.WING if car[_STATUS_DRS_ALLOWED] else OvertakeAid.NONE
        return state

    def _pit_speed_state(self, at: float, packet: bytes, player: int) -> dict[Topic, object]:
        self._speed = struct.unpack_from("<H", packet, _HEADER_BYTES + player * _TELEMETRY_CAR_BYTES)[0]
        if self._pit_limit is None or self._in_pit_lane is None:
            return {}
        if not self._in_pit_lane:
            return {Topic.PIT_SPEED_MARGIN_KMH: None}
        return {Topic.PIT_SPEED_MARGIN_KMH: self._speed - self._pit_limit}

    def _energy_state(self, at: float, packet: bytes, player: int) -> dict[Topic, object]:
        if self._formula != _F1_26_CAR:
            return {}
        active = packet[_HEADER_BYTES + player * _TELEMETRY_2_CAR_BYTES + _TELEMETRY_2_OVERTAKE_ACTIVE]
        return {Topic.OVERTAKE_AID: OvertakeAid.ENERGY if active else OvertakeAid.NONE}

    def _alongside_state(self, at: float, packet: bytes, player: int) -> dict[Topic, object]:
        if self._session_type is None or self._cars_around is None:
            return {}
        if not self._cars_around or self._session_type in _SESSIONS_OF_GHOSTS:
            self._alongside.forget()
            return {Topic.CAR_ALONGSIDE: Alongside.NONE}
        start = _HEADER_BYTES + player * _MOTION_CAR_BYTES
        directions = [part / _MOTION_DIRECTION_ONE
                      for part in _MOTION_DIRECTIONS.unpack_from(packet, start + _MOTION_DIRECTIONS_AT)]
        own = OwnCar(_MOTION_POSITION.unpack_from(packet, start), tuple(directions[:3]), tuple(directions[3:]))
        places = [_MOTION_POSITION.unpack_from(packet, _HEADER_BYTES + car * _MOTION_CAR_BYTES)
                  for car in self._cars_around]
        return {Topic.CAR_ALONGSIDE: self._alongside.see(at, own, [place for place in places if any(place)])}
