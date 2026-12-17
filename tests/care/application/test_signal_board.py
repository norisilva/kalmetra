from kalmetra.care.application.signal_board import SignalBoard
from kalmetra.care.domain.alerts import Flag, Signal, Topic


def test_a_state_is_kept_until_it_changes():
    board = SignalBoard()

    assert board.hear(Signal(Topic.FLAG, Flag.BLUE, 1.0))
    assert not board.hear(Signal(Topic.FLAG, Flag.BLUE, 2.0))  # every packet tells it again
    assert board.hear(Signal(Topic.FLAG, Flag.NONE, 3.0))
    assert board.states == {Topic.FLAG: Flag.NONE}


def test_a_moment_stays_for_five_seconds_and_each_one_has_its_own_id():
    board = SignalBoard(first_id=7)
    board.hear(Signal(Topic.START_LIGHTS, 1, 1.0))
    board.hear(Signal(Topic.START_LIGHTS, 2, 2.0))

    assert [(moment.id, moment.topic, moment.value, moment.at) for moment in board.moments] == [
        (7, Topic.START_LIGHTS, 1, 1.0), (8, Topic.START_LIGHTS, 2, 2.0)]
    assert not board.drop_over(5.9)
    assert board.drop_over(6.0)
    assert [moment.id for moment in board.moments] == [8]


def test_a_new_session_forgets_what_was_known():
    board = SignalBoard()
    board.hear(Signal(Topic.FLAG, Flag.YELLOW, 1.0))
    board.hear(Signal(Topic.RED_FLAG, None, 1.0))

    assert board.hear(Signal(Topic.SESSION_RESET, None, 2.0))
    assert (board.states, board.moments) == ({}, [])
    assert not board.forget()


def test_moments_never_pile_up():
    board = SignalBoard()
    for number in range(100):
        board.hear(Signal(Topic.RED_FLAG, None, 1.0))

    assert len(board.moments) == 16
