"""F1 25 packets in the 2026 format, built from the structures in EA's document, independent of kalmetra's readers."""

import struct

SESSION_UID = 0xBC66
CARS = 24  # cs_maxNumCarsInUDPData in the 2026 format
HEADER = struct.Struct("<HBBBBBQfIIBB")
LAP_DATA = struct.Struct("<IIHBHBHBHBfffBBBBBBBBBBBBBBBHHBfB")
CAR_TELEMETRY = struct.Struct("<HfffBbHBBH4H4B4BB4f4B")
PARTICIPANT = struct.Struct("<BHHHBBB32sBBHBB12s")
FINAL_CLASSIFICATION = struct.Struct("<BBBBBBBIdBBB8B8B8B")
LAP_HISTORY = struct.Struct("<IHBHBHBB")

SESSION_BODY_BYTES = 897
NETWORK_GAME_OFFSET = 125  # after 19 bytes of session fields, 21 marshal zones of 5 bytes and the safety car status
AI_DIFFICULTY_OFFSET = 640  # after 64 weather samples of 8 bytes and the forecast accuracy
GAME_MODE_OFFSET = 665


def header(packet_id: int, player_car: int = 0, session_uid: int = SESSION_UID) -> bytes:
    return HEADER.pack(2026, 25, 1, 0, 1, packet_id, session_uid, 0.0, 0, 0, player_car, 255)


def session_packet(session_type=15, track=29, formula=13, online=False, total_laps=5, track_length=6174,
                   game_mode=4, ai_difficulty=90, packet_id=1) -> bytes:
    body = bytearray(SESSION_BODY_BYTES)
    body[3] = total_laps
    struct.pack_into("<H", body, 4, track_length)
    body[6], body[7], body[8] = session_type, track & 0xFF, formula
    body[NETWORK_GAME_OFFSET] = int(online)
    body[AI_DIFFICULTY_OFFSET] = ai_difficulty
    body[GAME_MODE_OFFSET] = game_mode
    return header(packet_id) + bytes(body)


def lap_data_packet(cars: dict[int, tuple[float, int, int]], player_car: int = 0) -> bytes:
    """cars: index -> (lap distance in metres, current lap number, result status)."""
    items = []
    for index in range(CARS):
        distance, lap, status = cars.get(index, (0.0, 0, 0))
        values = [0] * 33
        values[10], values[14], values[26] = distance, lap, status
        values[10:13] = [float(v) for v in values[10:13]]
        values[31] = 0.0
        items.append(LAP_DATA.pack(*values))
    return header(2, player_car) + b"".join(items) + b"\xff\xff"


def telemetry_packet(speeds: dict[int, int]) -> bytes:
    items = []
    for index in range(CARS):
        values = [speeds.get(index, 0), 0.0, 0.0, 0.0] + [0] * 19 + [0.0] * 4 + [0] * 4
        items.append(CAR_TELEMETRY.pack(*values))
    return header(6) + b"".join(items) + bytes(3)


NETWORK_HUMAN = 65535


def participants_packet(entries: dict[int, tuple[bool, int, str]], player_car: int = 0,
                        driver_ids: dict[int, int] | None = None) -> bytes:
    """entries: index -> (AI controlled, team id, name); driver_ids: index -> driver id, 0 when left out."""
    items = []
    for index in range(CARS):
        ai, team, name = entries.get(index, (False, 0, ""))
        driver = (driver_ids or {}).get(index, 0)
        items.append(PARTICIPANT.pack(int(ai), driver, 0, team, 0, 0, 0, name.encode(), 0, 0, 0, 0, 0, bytes(12)))
    return header(4, player_car) + bytes([len(entries)]) + b"".join(items)


def final_classification_packet(results: dict[int, tuple[int, int, int, int, int, float, int]]) -> bytes:
    """results: index -> (position, laps, grid, result status, best lap ms, race time s, penalty s)."""
    items = []
    for index in range(CARS):
        position, laps, grid, status, best, race_time, penalty = results.get(index, (0, 0, 0, 0, 0, 0.0, 0))
        items.append(FINAL_CLASSIFICATION.pack(position, laps, grid, 0, 0, status, 0, best, race_time, penalty, 0, 0,
                                               *[0] * 24))
    return header(8) + bytes([len(results)]) + b"".join(items)


def _minutes_split(milliseconds: int) -> tuple[int, int]:
    return milliseconds % 60_000, milliseconds // 60_000


def history_packet(car: int, laps: list[tuple[int, int, int, int, bool]]) -> bytes:
    """laps: (lap ms, sector 1 ms, sector 2 ms, sector 3 ms, valid)."""
    records = [LAP_HISTORY.pack(time, *_minutes_split(s1), *_minutes_split(s2), *_minutes_split(s3),
                                0x0F if valid else 0x0E) for time, s1, s2, s3, valid in laps]
    records += [LAP_HISTORY.pack(0, 0, 0, 0, 0, 0, 0, 0)] * (100 - len(laps))
    return header(11) + bytes([car, len(laps), 0, 0, 0, 0, 0]) + b"".join(records) + bytes(8 * 3)
