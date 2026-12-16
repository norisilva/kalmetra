import pytest

from kalmetra.care.application.break_reminder import BreakReminder
from kalmetra.care.domain.alerts import Signal, Topic

MINUTE = 60.0


class Player:
    """Plays for a while, telling each second what the game tells."""

    def __init__(self, every: int = 60) -> None:
        self.breaks = BreakReminder(every)
        self.now = 1000.0
        self.reminded: list[int] = []

    def play(self, minutes: float, driving: bool = True) -> "Player":
        for _ in range(round(minutes * MINUTE)):
            self.now += 1
            self.breaks.hear([Signal(Topic.DRIVING, driving, self.now)])
            self._look()
        return self

    def away(self, minutes: float) -> "Player":
        for _ in range(round(minutes * MINUTE)):
            self.now += 1
            self._look()
        return self

    def _look(self) -> None:
        due = self.breaks.minutes_due(self.now)
        if due is not None:
            self.reminded.append(due)


def test_nothing_before_the_game_is_ever_heard():
    assert Player().away(200).reminded == []


def test_it_waits_for_the_driver_to_stop_driving():
    player = Player().play(75)
    assert player.reminded == []
    assert player.play(0.1, driving=False).reminded == []  # not the moment it stops: the car may still be slowing down
    assert player.play(0.1, driving=False).reminded == [75]


def test_in_the_garage_it_comes_as_soon_as_the_time_is_up():
    assert Player().play(61, driving=False).reminded == [60]


def test_leaving_to_a_menu_or_a_pause_counts_as_not_driving_after_a_few_seconds():
    player = Player().play(70)
    player.away(0.1)
    assert player.reminded == []
    assert player.away(0.2).reminded == [70]


def test_a_short_stop_between_two_drives_is_not_the_moment():
    player = Player().play(70)
    for _ in range(5):
        player.play(0.1, driving=False).play(0.1)
    assert player.reminded == []


def test_before_the_time_is_up_it_says_nothing():
    assert Player().play(50).play(5, driving=False).away(9).reminded == []


def test_ten_minutes_away_is_a_break_and_the_time_starts_over():
    player = Player().play(50).away(10.1).play(50).play(5, driving=False)
    assert player.reminded == []
    assert player.play(6, driving=False).reminded == [60]


def test_waiting_in_a_menu_never_makes_a_break_due():
    assert Player().play(55).away(9).reminded == []


def test_another_session_does_not_start_the_time_over():
    player = Player().play(40)
    player.breaks.hear([Signal(Topic.SESSION_RESET, None, player.now)])
    assert player.play(21).play(0.2, driving=False).reminded == [61]


def test_who_goes_on_playing_is_reminded_only_after_the_whole_time_again():
    assert Player().play(61, driving=False).play(58, driving=False).reminded == [60]
    assert Player().play(61, driving=False).play(60, driving=False).reminded == [60, 120]


@pytest.mark.parametrize("every", [30, 180])
def test_how_often_is_up_to_the_driver_and_can_change_at_any_time(every):
    player = Player().play(20, driving=False)
    player.breaks.every = every
    assert player.play(every - 21, driving=False).reminded == []
    assert player.play(2, driving=False).reminded == [every]
