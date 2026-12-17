from kalmetra.care.application.alert_board import AlertBoard
from kalmetra.care.domain.alerts import Alert, Topic


def alert(topic: Topic, key: str, at: float = 100.0, priority: int = 2, shown_for: float | None = None) -> Alert:
    return Alert(topic, f"care.alert.{key}", priority, at, at + 1.0, shown_for=shown_for)


def keys(board: AlertBoard) -> list[str]:
    return [shown.alert.text_key.removeprefix("care.alert.") for shown in board.shown()]


def test_an_alert_that_lasts_stays_until_it_ends():
    board = AlertBoard()
    board.announce(alert(Topic.FLAG, "blue_flag"))
    assert not board.drop_over(10_000.0)
    assert keys(board) == ["blue_flag"]
    assert board.end(Topic.FLAG)
    assert keys(board) == []


def test_ending_what_is_not_there_changes_nothing():
    assert not AlertBoard().end(Topic.FLAG)


def test_an_alert_of_a_moment_leaves_by_itself():
    board = AlertBoard()
    board.announce(alert(Topic.LIGHTS_OUT, "lights_out", at=100.0, shown_for=5.0))
    assert not board.drop_over(104.9)
    assert board.drop_over(105.0)
    assert keys(board) == []


def test_the_most_urgent_comes_first_and_then_the_newest():
    board = AlertBoard()
    board.announce(alert(Topic.OVERTAKE_AID, "overtake_aid", priority=4))
    board.announce(alert(Topic.SAFETY_CAR, "safety_car", priority=2))
    board.announce(alert(Topic.FLAG, "yellow_flag", priority=2))
    assert keys(board) == ["yellow_flag", "safety_car", "overtake_aid"]


def test_a_new_alert_takes_the_place_of_the_last_one_on_the_same_matter_and_can_be_told_apart():
    board = AlertBoard()
    board.announce(alert(Topic.START_LIGHTS, "start_light", at=100.0))
    first = board.shown()[0].id
    board.announce(alert(Topic.START_LIGHTS, "start_light", at=101.0))
    assert len(board.shown()) == 1
    assert board.shown()[0].id > first


def test_the_numbers_also_grow_from_one_recording_to_the_next():
    earlier, later = AlertBoard(first_id=1_000), AlertBoard(first_id=2_000)
    for board in (earlier, later):
        board.announce(alert(Topic.FLAG, "blue_flag"))
    assert later.shown()[0].id > earlier.shown()[0].id
