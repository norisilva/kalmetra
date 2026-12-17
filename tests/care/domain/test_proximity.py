import math

import pytest

from kalmetra.care.domain.alerts import Alongside
from kalmetra.care.domain.proximity import AlongsideWatch, OwnCar

FRAME = 1 / 60
NORTH = OwnCar(position=(100.0, 5.0, 200.0), forward=(0.0, 0.0, 1.0), right=(-1.0, 0.0, 0.0))


def car(right: float, ahead: float, above: float = 0.0, own: OwnCar = NORTH) -> tuple[float, float, float]:
    """Where a car is, told from the driver's seat."""
    return tuple(p + right * r + ahead * f + up
                 for p, r, f, up in zip(own.position, own.right, own.forward, (0.0, above, 0.0)))


def seen(watch: AlongsideWatch, *others, seconds: float, start: float = 0.0, own: OwnCar = NORTH) -> list[Alongside]:
    return [watch.see(start + i * FRAME, own, others) for i in range(round(seconds / FRAME))]


def settled(*others, own: OwnCar = NORTH) -> Alongside:
    return seen(AlongsideWatch(), *others, seconds=0.5, own=own)[-1]


@pytest.mark.parametrize(("others", "expected"), [
    ([], Alongside.NONE),
    ([car(-2.5, 0)], Alongside.LEFT),
    ([car(2.5, 0)], Alongside.RIGHT),
    ([car(-2.5, 1), car(3.0, -1)], Alongside.BOTH),
    ([car(-2.5, 1), car(-5.0, 0)], Alongside.LEFT),
    ([car(0.3, 6)], Alongside.NONE),  # in line, ahead
    ([car(0.3, 0)], Alongside.NONE),  # through the driver's car: one without collisions
    ([car(1.4, 0)], Alongside.NONE),
    ([car(1.6, 0)], Alongside.RIGHT),
    ([car(5.9, 0)], Alongside.RIGHT),
    ([car(6.1, 0)], Alongside.NONE),
    ([car(2.5, 5.4)], Alongside.RIGHT),
    ([car(2.5, -5.4)], Alongside.RIGHT),
    ([car(2.5, 5.6)], Alongside.NONE),
    ([car(2.5, -5.6)], Alongside.NONE),
    ([car(2.5, 0, above=2.0)], Alongside.RIGHT),
    ([car(2.5, 0, above=6.0)], Alongside.NONE),  # on the bridge over this road
    ([car(2.5, 0, above=-6.0)], Alongside.NONE),
])
def test_which_side_has_a_car(others, expected):
    assert settled(*others) is expected


@pytest.mark.parametrize("degrees", range(0, 360, 45))
def test_the_side_is_the_drivers_whatever_way_the_car_points(degrees):
    turn = math.radians(degrees)
    own = OwnCar((10.0, 0.0, -30.0), (math.sin(turn), 0.0, math.cos(turn)), (-math.cos(turn), 0.0, math.sin(turn)))

    assert settled(car(-3, 2, own=own), own=own) is Alongside.LEFT
    assert settled(car(3, -2, own=own), own=own) is Alongside.RIGHT


def test_a_car_counts_only_after_a_tenth_of_a_second():
    told = seen(AlongsideWatch(), car(2.5, 0), seconds=0.2)

    assert told.index(Alongside.RIGHT) == pytest.approx(0.1 / FRAME, abs=1)


def test_a_car_that_flickers_in_and_out_is_told_once():
    watch, told = AlongsideWatch(), seen(AlongsideWatch(), seconds=0)
    for i in range(10):  # a tenth of a second out, a fifth in
        told += seen(watch, car(2.5, 0), seconds=0.2, start=i * 0.3)
        told += seen(watch, car(2.5, 20), seconds=0.1, start=i * 0.3 + 0.2)

    changes = [now for before, now in zip([Alongside.NONE, *told], told) if now is not before]
    assert changes == [Alongside.RIGHT]


def test_a_car_is_gone_only_after_three_tenths_of_a_second():
    watch = AlongsideWatch()
    seen(watch, car(2.5, 0), seconds=0.5)
    told = seen(watch, car(2.5, 20), seconds=0.5, start=0.5)

    assert told.index(Alongside.NONE) == pytest.approx(0.3 / FRAME, abs=1)


def test_a_car_already_alongside_stays_until_a_little_past_the_edge():
    for edge in (car(2.5, 6.4), car(6.4, 0), car(1.1, 0)):
        watch = AlongsideWatch()
        seen(watch, car(2.5, 0), seconds=0.5)
        assert seen(watch, edge, seconds=1.0, start=0.5)[-1] is Alongside.RIGHT
        assert settled(edge) is Alongside.NONE


def test_after_a_gap_it_starts_over():
    watch = AlongsideWatch()
    seen(watch, car(2.5, 0), seconds=0.5)

    assert watch.see(5.0, NORTH, [car(2.5, 0)]) is Alongside.NONE
    assert seen(watch, car(2.5, 0), seconds=0.3, start=5.0 + FRAME)[-1] is Alongside.RIGHT


def test_what_was_seen_can_be_forgotten():
    watch = AlongsideWatch()
    seen(watch, car(2.5, 0), seconds=0.5)
    watch.forget()

    assert watch.see(0.5, NORTH, []) is Alongside.NONE
