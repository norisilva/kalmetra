"""Which sides of the driver's car have another one, from where the cars are. The same for every game."""
from collections.abc import Iterable
from dataclasses import dataclass

from kalmetra.care.domain.alerts import Alongside

Vector = tuple[float, float, float]

# In metres, from the middle of one car to the middle of the other. Measured over 211 overtakes in 8 real races.
NEAREST_ASIDE = 1.5  # closer than this it is in line, or it goes through the driver's car, which some sessions allow
FARTHEST_ASIDE = 6.0
AHEAD_OR_BEHIND = 5.5  # about the length of a car: past it they no longer overlap
ABOVE_OR_BELOW = 3.0  # a road that crosses over this one
STAYS_ASIDE = 0.5  # a car already alongside stays until it is this much past the edge
STAYS_AHEAD = 1.0

# In seconds.
ENTERS_AFTER = 0.1
LEAVES_AFTER = 0.3
LONGEST_GAP = 0.5  # without positions for longer, what was seen no longer counts


@dataclass(frozen=True, slots=True)
class OwnCar:
    position: Vector
    forward: Vector  # of length one, as `right`
    right: Vector


class _Side:
    """One side of the car. It changes only once the new state has lasted."""

    __slots__ = ("taken", "_changing_since")

    def __init__(self) -> None:
        self.taken = False
        self._changing_since: float | None = None

    def see(self, at: float, taken: bool) -> None:
        if taken is self.taken:
            self._changing_since = None
            return
        if self._changing_since is None:
            self._changing_since = at
        if at - self._changing_since >= (ENTERS_AFTER if taken else LEAVES_AFTER):
            self.taken, self._changing_since = taken, None


class AlongsideWatch:
    def __init__(self) -> None:
        self.forget()

    def forget(self) -> None:
        self._left, self._right = _Side(), _Side()
        self._last: float | None = None

    def see(self, at: float, own: OwnCar, others: Iterable[Vector]) -> Alongside:
        if self._last is not None and abs(at - self._last) > LONGEST_GAP:
            self.forget()
        self._last = at
        left, right = self._taken_sides(own, others)
        self._left.see(at, left)
        self._right.see(at, right)
        if self._left.taken:
            return Alongside.BOTH if self._right.taken else Alongside.LEFT
        return Alongside.RIGHT if self._right.taken else Alongside.NONE

    def _taken_sides(self, own: OwnCar, others: Iterable[Vector]) -> tuple[bool, bool]:
        x, y, z = own.position
        forward_x, forward_y, forward_z = own.forward
        right_x, right_y, right_z = own.right
        farthest = FARTHEST_ASIDE + AHEAD_OR_BEHIND + STAYS_ASIDE + STAYS_AHEAD
        left = right = False
        for other_x, other_y, other_z in others:
            dx, dy, dz = other_x - x, other_y - y, other_z - z
            if abs(dx) > farthest or abs(dz) > farthest or abs(dy) > ABOVE_OR_BELOW:
                continue  # most cars, most of the time: this runs on every packet
            aside = dx * right_x + dy * right_y + dz * right_z
            ahead = dx * forward_x + dy * forward_y + dz * forward_z
            if aside < 0:
                left = left or _is_alongside(-aside, abs(ahead), self._left.taken)
            else:
                right = right or _is_alongside(aside, abs(ahead), self._right.taken)
        return left, right


def _is_alongside(aside: float, ahead: float, already: bool) -> bool:
    more_aside, more_ahead = (STAYS_ASIDE, STAYS_AHEAD) if already else (0.0, 0.0)
    return NEAREST_ASIDE - more_aside <= aside <= FARTHEST_ASIDE + more_aside and ahead <= AHEAD_OR_BEHIND + more_ahead
