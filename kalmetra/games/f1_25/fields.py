"""Raw reads of the fields Kalmetra uses: the inherited parsers are slower and turn unknown codes into 255."""

from typing import NamedTuple

from kalmetra.games.f1_25.packets import F1PacketType, PacketHeader
from kalmetra.games.f1_25.packets.common import get_num_cars
from kalmetra.games.f1_25.packets.packet_1_session_data import MarshalZone, PacketSessionData, WeatherForecastSample
from kalmetra.games.f1_25.packets.packet_2_lap_data import LapData
from kalmetra.games.f1_25.packets.packet_4_participants_data import ParticipantData
from kalmetra.games.f1_25.packets.packet_6_car_telemetry_data import CarTelemetryData
from kalmetra.games.f1_25.packets.packet_8_final_classification_data import FinalClassificationData
from kalmetra.games.f1_25.packets.packet_11_session_history_data import LapHistoryData

PACKET_FORMAT = 2026
CARS = get_num_cars(PACKET_FORMAT)
_HEADER = PacketHeader.COMPILED_PACKET_STRUCT
_BODY = PacketHeader.PACKET_LEN
_PACKET_ID_OFFSET = 6
_PLAYER_CAR_INDEX = 10
_NETWORK_HUMAN_DRIVER = 65535

_SESSION = PacketSessionData.COMPILED_PACKET_STRUCT_SECTION_0
_NETWORK_OFFSET = _BODY + _SESSION.size + PacketSessionData.F1_24_MAX_NUM_MARSHAL_ZONES * MarshalZone.PACKET_LEN
_NETWORK = PacketSessionData.COMPILED_PACKET_STRUCT_SECTION_2
_ASSISTS_OFFSET = (
    _NETWORK_OFFSET + _NETWORK.size
    + PacketSessionData.F1_24_MAX_NUM_WEATHER_FORECAST_SAMPLES * WeatherForecastSample.PACKET_LEN
)
_ASSISTS = PacketSessionData.COMPILED_PACKET_STRUCT_SECTION_4
SESSION_PACKET_BYTES = _ASSISTS_OFFSET + _ASSISTS.size

_LAP = LapData.COMPILED_PACKET_STRUCT_24
_TELEMETRY = CarTelemetryData.COMPILED_PACKET_STRUCT_2026
_PARTICIPANT = ParticipantData.COMPILED_PACKET_STRUCT_26_BASE
_PARTICIPANT_STRIDE = ParticipantData.PACKET_LEN_26
_RESULT = FinalClassificationData.COMPILED_PACKET_STRUCT_25
_LAP_RECORD = LapHistoryData.COMPILED_PACKET_STRUCT
_HISTORY_LAPS = 100
_HISTORY_FIRST_LAP = _BODY + 7


class SessionFields(NamedTuple):
    session_type: int
    track: int
    formula: int
    online: bool
    total_laps: int
    track_length: int
    game_mode: int
    ai_difficulty: int


class LapPosition(NamedTuple):
    car: int
    lap_distance: float
    lap_number: int
    result_status: int


class Participant(NamedTuple):
    car: int
    ai: bool
    team: int
    name: str
    network_human: bool


class FinalResult(NamedTuple):
    car: int
    position: int
    laps: int
    grid: int
    status: int
    best_lap_ms: int
    race_time_ms: int
    penalty_ms: int


class LapRecord(NamedTuple):
    lap_number: int
    lap_time_ms: int
    sector_times_ms: tuple[int, int, int]
    valid: bool


def _is(packet: bytes, packet_type: F1PacketType, length: int) -> bool:
    return len(packet) >= length and packet[_PACKET_ID_OFFSET] == packet_type.value


def packet_id(packet: bytes) -> int | None:
    return packet[_PACKET_ID_OFFSET] if len(packet) > _PACKET_ID_OFFSET else None


def player_car(packet: bytes) -> int:
    return _HEADER.unpack_from(packet)[_PLAYER_CAR_INDEX]


def session_fields(packet: bytes) -> SessionFields | None:
    if not _is(packet, F1PacketType.SESSION, SESSION_PACKET_BYTES):
        return None
    session = _SESSION.unpack_from(packet, _BODY)
    assists = _ASSISTS.unpack_from(packet, _ASSISTS_OFFSET)
    return SessionFields(
        session_type=session[5],
        track=session[6],
        formula=session[7],
        online=bool(_NETWORK.unpack_from(packet, _NETWORK_OFFSET)[1]),
        total_laps=session[3],
        track_length=session[4],
        game_mode=assists[17],
        ai_difficulty=assists[1],
    )


def lap_positions(packet: bytes) -> list[LapPosition]:
    if not _is(packet, F1PacketType.LAP_DATA, _BODY + CARS * _LAP.size):
        return []
    return [
        LapPosition(car, values[10], values[14], values[26])
        for car, values in enumerate(_LAP.iter_unpack(packet[_BODY : _BODY + CARS * _LAP.size]))
    ]


def car_speeds(packet: bytes) -> list[int]:
    if not _is(packet, F1PacketType.CAR_TELEMETRY, _BODY + CARS * _TELEMETRY.size):
        return []
    return [values[0] for values in _TELEMETRY.iter_unpack(packet[_BODY : _BODY + CARS * _TELEMETRY.size])]


def participants(packet: bytes) -> list[Participant]:
    if not _is(packet, F1PacketType.PARTICIPANTS, _BODY + 1 + CARS * _PARTICIPANT_STRIDE):
        return []
    active = min(packet[_BODY], CARS)
    found = []
    for car in range(active):
        values = _PARTICIPANT.unpack_from(packet, _BODY + 1 + car * _PARTICIPANT_STRIDE)
        name = values[7].split(b"\0", 1)[0].decode("utf-8", errors="replace")
        found.append(Participant(car, ai=bool(values[0]), team=values[3], name=name,
                                 network_human=values[1] == _NETWORK_HUMAN_DRIVER))
    return found


def final_results(packet: bytes) -> list[FinalResult]:
    if not _is(packet, F1PacketType.FINAL_CLASSIFICATION, _BODY + 1 + CARS * _RESULT.size):
        return []
    classified = min(packet[_BODY], CARS)
    results = []
    for car in range(classified):
        values = _RESULT.unpack_from(packet, _BODY + 1 + car * _RESULT.size)
        results.append(FinalResult(
            car, position=values[0], laps=values[1], grid=values[2], status=values[5], best_lap_ms=values[7],
            race_time_ms=round(values[8] * 1000), penalty_ms=values[9] * 1000,
        ))
    return results


def lap_history(packet: bytes) -> tuple[int, list[LapRecord]] | None:
    if not _is(packet, F1PacketType.SESSION_HISTORY, _HISTORY_FIRST_LAP + _HISTORY_LAPS * _LAP_RECORD.size):
        return None
    car, lap_count = packet[_BODY], min(packet[_BODY + 1], _HISTORY_LAPS)
    laps = []
    for index in range(lap_count):
        time, s1, s1_min, s2, s2_min, s3, s3_min, flags = _LAP_RECORD.unpack_from(
            packet, _HISTORY_FIRST_LAP + index * _LAP_RECORD.size
        )
        if time:
            sectors = (s1_min * 60_000 + s1, s2_min * 60_000 + s2, s3_min * 60_000 + s3)
            laps.append(LapRecord(index + 1, time, sectors, valid=bool(flags & 0x01)))
    return car, laps
