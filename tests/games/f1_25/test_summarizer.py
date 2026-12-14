from kalmetra.domain.history import CarSummary, LapSummary
from kalmetra.games.f1_25.game import F125Game
from kalmetra.games.f1_25.summarizer import F125SessionSummarizer
from tests.games.f1_25.packets_2026 import (
    final_classification_packet,
    history_packet,
    NETWORK_HUMAN,
    lap_data_packet,
    participants_packet,
    session_packet,
    telemetry_packet,
)

ACTIVE = 2
TRACK_LENGTH = 6000


def summarize(*packets: bytes):
    summarizer = F125SessionSummarizer()
    for packet in packets:
        summarizer.observe(packet)
    return summarizer.summary()


def at(car: int, distance: float, lap: int, speed: int) -> list[bytes]:
    return [lap_data_packet({car: (distance, lap, ACTIVE)}), telemetry_packet({car: speed})]


def test_laps_come_from_the_latest_history_of_each_car():
    early = history_packet(3, [(91500, 30100, 31200, 30200, True)])
    late = history_packet(3, [(91500, 30100, 31200, 30200, True), (92000, 30500, 31000, 30500, False)])

    laps = summarize(early, late).laps

    assert laps == (
        LapSummary(3, 1, 91500, (30100, 31200, 30200), valid=True),
        LapSummary(3, 2, 92000, (30500, 31000, 30500), valid=False),
    )


def test_top_speed_counts_the_new_lap_before_another_cars_lap_number_catches_up():
    packets = [
        session_packet(track_length=TRACK_LENGTH),
        *at(5, 5900.0, 1, 300),
        *at(5, 15.0, 1, 280),  # over the line, the number still says lap 1
        *at(5, 40.0, 2, 270),
        history_packet(5, [(90000, 30000, 30000, 30000, True), (91000, 30000, 31000, 30000, True)]),
    ]

    laps = summarize(*packets).laps

    assert [(lap.lap_number, lap.top_speed_kmh) for lap in laps] == [(1, 300), (2, 280)]


def test_after_a_flashback_over_the_line_speeds_count_for_the_lap_again():
    packets = [
        session_packet(track_length=TRACK_LENGTH),
        *at(5, 5900.0, 1, 300),
        *at(5, 15.0, 1, 280),
        *at(5, 5850.0, 1, 320),  # flashback to before the line
        history_packet(5, [(90000, 30000, 30000, 30000, True), (91000, 30000, 31000, 30000, True)]),
    ]

    laps = summarize(*packets).laps

    assert [(lap.lap_number, lap.top_speed_kmh) for lap in laps] == [(1, 320), (2, 280)]


def test_without_the_track_length_the_lap_number_is_taken_as_it_comes():
    packets = [*at(5, 5900.0, 1, 300), *at(5, 15.0, 1, 280),
               history_packet(5, [(90000, 30000, 30000, 30000, True)])]

    assert [lap.top_speed_kmh for lap in summarize(*packets).laps] == [300]


def test_inactive_cars_add_no_speed():
    packets = [session_packet(track_length=TRACK_LENGTH), lap_data_packet({5: (100.0, 1, 1)}),
               telemetry_packet({5: 999}), history_packet(5, [(90000, 30000, 30000, 30000, True)])]

    assert summarize(*packets).laps[0].top_speed_kmh is None


def test_only_the_player_and_ai_drivers_are_named():
    packets = [
        lap_data_packet({}, player_car=0),
        participants_packet({0: (False, 476, "Owner"), 1: (True, 477, "LECLERC"), 2: (False, 478, "Someone")}),
    ]

    cars = summarize(*packets).cars

    assert cars == (
        CarSummary(0, is_player=True, is_ai=False, driver_name="Owner", team="476"),
        CarSummary(1, is_player=False, is_ai=True, driver_name="LECLERC", team="477"),
        CarSummary(2, is_player=False, is_ai=False, driver_name=None, team="478"),
    )


def test_final_results_complete_the_cars_and_finish_the_session():
    packets = [
        participants_packet({0: (False, 476, "Owner"), 1: (True, 477, "LECLERC")}),
        final_classification_packet({0: (2, 13, 5, 3, 91234, 1342.5, 5), 1: (1, 13, 1, 4, 90111, 1339.0, 0)}),
    ]

    summary = summarize(*packets)

    assert summary.finished
    owner, leclerc = summary.cars
    assert (owner.final_position, owner.grid_position, owner.laps_completed, owner.best_lap_ms, owner.total_time_ms,
            owner.penalty_ms, owner.result) == (2, 5, 13, 91234, 1342500, 5000, "finished")
    assert leclerc.result == "did-not-finish"


def test_a_car_that_did_not_finish_has_no_total_time_and_no_lap_has_no_best_lap():
    # Measured on real captures: the game sends a best lap of 0 without a complete lap, and a partial time.
    packets = [final_classification_packet({0: (1, 13, 1, 3, 90000, 1339.0, 0), 1: (2, 0, 2, 7, 0, 47.654, 0)})]

    winner, retired = summarize(*packets).cars

    assert (winner.best_lap_ms, winner.total_time_ms) == (90000, 1339000)
    assert (retired.best_lap_ms, retired.total_time_ms, retired.result) == (None, None, "retired")


def test_session_facts_are_decided_by_the_majority():
    default_first = session_packet(total_laps=0, game_mode=0, ai_difficulty=0)
    real = session_packet(total_laps=13, game_mode=4, ai_difficulty=95)

    extras = dict(summarize(default_first, real, real).extras)

    assert extras == {"game_mode": "grand-prix-23", "ai_difficulty": "95", "total_laps": "13", "packet_format": "2026"}


def test_facts_that_do_not_apply_are_left_out():
    online_race = summarize(session_packet(online=True, total_laps=5, ai_difficulty=0))
    time_trial = summarize(session_packet(game_mode=5, total_laps=0, ai_difficulty=0))

    assert dict(online_race.extras).keys() == {"game_mode", "total_laps", "packet_format"}
    assert dict(time_trial.extras).keys() == {"game_mode", "packet_format"}


def test_a_session_without_packets_has_an_empty_summary():
    summary = summarize()

    assert (summary.finished, summary.cars, summary.laps) == (False, (), ())


def test_each_session_gets_its_own_summarizer():
    game = F125Game()

    assert game.new_summarizer() is not game.new_summarizer()


def test_a_car_missing_from_the_last_participants_packet_is_kept():
    # Measured on a real race: the active car count went 22, 21, 20 and the last packet left the player out.
    full = participants_packet({0: (True, 477, "LECLERC"), 1: (False, 476, "Owner")}, player_car=1)
    later = participants_packet({0: (True, 477, "LECLERC")}, player_car=1)

    cars = summarize(full, later).cars

    assert [(car.car_index, car.driver_name) for car in cars] == [(0, "LECLERC"), (1, "Owner")]


def test_a_person_whose_car_the_ai_takes_over_stays_unnamed():
    joined = participants_packet({0: (False, 476, "Owner"), 1: (False, 477, "Someone")}, player_car=0)
    dropped = participants_packet({0: (False, 476, "Owner"), 1: (True, 477, "Someone")}, player_car=0)

    cars = summarize(joined, dropped).cars

    assert [(car.car_index, car.is_ai, car.driver_name) for car in cars] == [(0, False, "Owner"), (1, False, None)]


def test_a_car_marked_as_a_person_online_stays_unnamed():
    packet = participants_packet({0: (False, 476, "Owner"), 1: (True, 477, "Someone")}, player_car=0,
                                 driver_ids={1: NETWORK_HUMAN})

    cars = summarize(packet).cars

    assert (cars[1].is_ai, cars[1].driver_name) == (False, None)


def test_online_only_the_player_is_named():
    # An AI car online may be one the AI took over from a person in an earlier part of the session.
    packets = [session_packet(online=True),
               participants_packet({0: (False, 476, "Owner"), 1: (True, 477, "Someone")}, player_car=0)]

    cars = summarize(*packets).cars

    assert [(car.car_index, car.is_ai, car.driver_name) for car in cars] == [(0, False, "Owner"), (1, True, None)]
