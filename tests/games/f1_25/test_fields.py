import pytest

from kalmetra.games.f1_25 import fields
from tests.games.f1_25.packets_2026 import (
    final_classification_packet,
    history_packet,
    lap_data_packet,
    NETWORK_HUMAN,
    participants_packet,
    session_packet,
    telemetry_packet,
)


def test_session_fields_are_read_raw():
    packet = session_packet(session_type=9, track=99, formula=3, online=True, total_laps=12, track_length=5412,
                            game_mode=7, ai_difficulty=95)

    assert fields.session_fields(packet) == fields.SessionFields(
        session_type=9, track=99, formula=3, online=True, total_laps=12, track_length=5412, game_mode=7,
        ai_difficulty=95,
    )


@pytest.mark.parametrize("reader", [fields.session_fields, fields.lap_positions, fields.car_speeds,
                                    fields.participants, fields.final_results, fields.lap_history])
def test_a_packet_of_another_kind_or_too_short_reads_as_nothing(reader):
    assert not reader(b"\x00" * 10)
    assert not reader(session_packet(packet_id=3))


def test_lap_positions_give_distance_lap_and_status_per_car():
    packet = lap_data_packet({0: (1234.5, 3, 2), 23: (10.0, 4, 3)})

    positions = fields.lap_positions(packet)

    assert positions[0] == fields.LapPosition(0, 1234.5, 3, 2)
    assert positions[23] == fields.LapPosition(23, 10.0, 4, 3)
    assert len(positions) == 24


def test_car_speeds_come_for_every_car():
    speeds = fields.car_speeds(telemetry_packet({0: 312, 23: 298}))

    assert (speeds[0], speeds[23], len(speeds)) == (312, 298, 24)


def test_participants_keep_only_the_active_cars():
    packet = participants_packet({0: (False, 476, "Owner"), 1: (True, 477, "LECLERC")}, player_car=0)

    assert fields.participants(packet) == [
        fields.Participant(0, ai=False, team=476, name="Owner", network_human=False),
        fields.Participant(1, ai=True, team=477, name="LECLERC", network_human=False),
    ]


def test_a_person_playing_online_is_marked_by_the_driver_id():
    packet = participants_packet({0: (False, 476, "Owner"), 1: (False, 477, "Someone")},
                                 driver_ids={1: NETWORK_HUMAN})

    assert [participant.network_human for participant in fields.participants(packet)] == [False, True]


def test_final_results_keep_only_the_classified_cars():
    packet = final_classification_packet({0: (2, 13, 5, 3, 91234, 1342.5, 5), 1: (1, 13, 1, 3, 90111, 1339.0, 0)})

    assert fields.final_results(packet) == [
        fields.FinalResult(0, position=2, laps=13, grid=5, status=3, best_lap_ms=91234, race_time_ms=1342500,
                           penalty_ms=5000),
        fields.FinalResult(1, position=1, laps=13, grid=1, status=3, best_lap_ms=90111, race_time_ms=1339000,
                           penalty_ms=0),
    ]


def test_lap_history_keeps_the_finished_laps_of_one_car():
    packet = history_packet(7, [(91500, 30100, 31200, 30200, True), (92000, 30500, 31000, 30500, False), (0, 0, 0, 0, True)])

    car, laps = fields.lap_history(packet)

    assert car == 7
    assert laps == [
        fields.LapRecord(1, 91500, (30100, 31200, 30200), valid=True),
        fields.LapRecord(2, 92000, (30500, 31000, 30500), valid=False),
    ]


def test_sector_times_over_a_minute_add_the_minutes():
    _, laps = fields.lap_history(history_packet(0, [(200_000, 75_250, 64_500, 60_250, True)]))

    assert laps[0].sector_times_ms == (75_250, 64_500, 60_250)


def test_the_player_car_comes_from_the_header():
    assert fields.player_car(lap_data_packet({}, player_car=19)) == 19
