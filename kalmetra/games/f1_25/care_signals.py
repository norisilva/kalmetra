import struct
from enum import IntEnum

from kalmetra.care.domain.alerts import Flag, OvertakeAid, SafetyCar, Signal, Topic
from kalmetra.games.f1_25.fields import PACKET_FORMAT
from kalmetra.games.f1_25.packets import CarStatusData, CarTelemetry2Data, CarTelemetryData, LapData, PacketHeader

_HEADER = struct.Struct("<HxxxxBQxxxxIxxxxB")  # format, packet id, session UID, frame, player car
_HEADER_BYTES = PacketHeader.PACKET_LEN
_FLASHBACK_FRAMES = 30  # a late packet is a few frames behind; a flashback goes back seconds

_SESSION, _LAP_DATA, _EVENT, _CAR_TELEMETRY, _CAR_STATUS, _CAR_TELEMETRY_2 = 1, 2, 3, 6, 7, 16
_ZEROED_SESSION_PACKETS = 2  # measured: the game sends the first two of every session without values
_MAX_CARS = 24  # cs_maxNumCarsInUDPData in the 2026 format

# Byte positions in the body of a packet, or in the part of one car, from the structures in EA's 2026 document.
_SESSION_FORMULA = 8
_SESSION_PIT_LIMIT = 13
_SESSION_SAFETY_CAR = 124

_LAP_CAR_BYTES = LapData.PACKET_LEN_24
_LAP_PIT_STATUS = 34
_LAP_INVALID = 37
_LAP_CORNER_CUTS = 40
_LAP_DRIVE_THROUGH = 41
_LAP_STOP_GO = 42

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
    _SESSION: _HEADER_BYTES + _SESSION_SAFETY_CAR + 1,
    _LAP_DATA: _HEADER_BYTES + _MAX_CARS * _LAP_CAR_BYTES,
    _EVENT: _HEADER_BYTES + _EVENT_START_LIGHTS + 1,
    _CAR_TELEMETRY: _HEADER_BYTES + _MAX_CARS * _TELEMETRY_CAR_BYTES,
    _CAR_STATUS: _HEADER_BYTES + _MAX_CARS * _STATUS_CAR_BYTES,
    _CAR_TELEMETRY_2: _HEADER_BYTES + _MAX_CARS * _TELEMETRY_2_CAR_BYTES,
}

_F1_26_CAR, _GENERIC_CAR = 13, 3


def _known(values: type[IntEnum], value: int) -> IntEnum | None:
    try:
        return values(value)
    except ValueError:
        return None


def _event_code(packet: bytes) -> bytes:
    return packet[_HEADER_BYTES:_HEADER_BYTES + _EVENT_CODE_BYTES]


class F125SignalTranslator:
    """Reads only the driver's car, straight from its bytes."""

    def __init__(self) -> None:
        self._session_uid: int | None = None
        self._frame = 0
        self._session_packets = 0
        self._has_car = False
        self._forget_session()
        self._in_pit_lane: bool | None = None  # unknown until the lap data says where the car is
        self._readers = {
            _SESSION: self._session_state,
            _LAP_DATA: self._lap_state,
            _CAR_TELEMETRY: self._pit_speed_state,
            _CAR_STATUS: self._status_state,
            _CAR_TELEMETRY_2: self._energy_state,
        }

    def _forget_session(self) -> None:
        self._formula: int | None = None
        self._pit_limit: int | None = None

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
            state = self._readers[packet_id](packet, player)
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
            self._in_pit_lane = None  # a flashback keeps the pit limit and the car: those do not change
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
        self._in_pit_lane = None
        self._frame = 0  # the frame goes back on the next packets: this event already told it
        return [Signal(Topic.SESSION_RESET, None, at)]

    def _session_state(self, packet: bytes, player: int) -> dict[Topic, object]:
        body = memoryview(packet)[_HEADER_BYTES:]
        self._formula, self._pit_limit = body[_SESSION_FORMULA], body[_SESSION_PIT_LIMIT]
        return {Topic.SAFETY_CAR: _known(SafetyCar, body[_SESSION_SAFETY_CAR])}

    def _lap_state(self, packet: bytes, player: int) -> dict[Topic, object]:
        start = _HEADER_BYTES + player * _LAP_CAR_BYTES
        car = memoryview(packet)[start:start + _LAP_CAR_BYTES]
        self._in_pit_lane = car[_LAP_PIT_STATUS] != 0
        return {
            Topic.IN_PIT_LANE: self._in_pit_lane,
            Topic.PENDING_PENALTIES: car[_LAP_DRIVE_THROUGH] + car[_LAP_STOP_GO],
            Topic.TRACK_LIMIT_WARNINGS: car[_LAP_CORNER_CUTS],
            Topic.LAP_INVALID: bool(car[_LAP_INVALID]),
        }

    def _status_state(self, packet: bytes, player: int) -> dict[Topic, object]:
        start = _HEADER_BYTES + player * _STATUS_CAR_BYTES
        car = memoryview(packet)[start:start + _STATUS_CAR_BYTES]
        state: dict[Topic, object] = {Topic.PIT_LIMITER: bool(car[_STATUS_PIT_LIMITER]),
                                      Topic.FLAG: _known(Flag, struct.unpack_from("<b", car, _STATUS_FLAG)[0])}
        if self._formula == _GENERIC_CAR:
            state[Topic.OVERTAKE_AID] = OvertakeAid.WING if car[_STATUS_DRS_ALLOWED] else OvertakeAid.NONE
        return state

    def _pit_speed_state(self, packet: bytes, player: int) -> dict[Topic, object]:
        if self._pit_limit is None or self._in_pit_lane is None:
            return {}
        if not self._in_pit_lane:
            return {Topic.PIT_SPEED_MARGIN_KMH: None}
        speed = struct.unpack_from("<H", packet, _HEADER_BYTES + player * _TELEMETRY_CAR_BYTES)[0]
        return {Topic.PIT_SPEED_MARGIN_KMH: speed - self._pit_limit}

    def _energy_state(self, packet: bytes, player: int) -> dict[Topic, object]:
        if self._formula != _F1_26_CAR:
            return {}
        active = packet[_HEADER_BYTES + player * _TELEMETRY_2_CAR_BYTES + _TELEMETRY_2_OVERTAKE_ACTIVE]
        return {Topic.OVERTAKE_AID: OvertakeAid.ENERGY if active else OvertakeAid.NONE}
