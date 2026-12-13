from collections import Counter

from kalmetra.domain.recording import SessionCategory, SessionDetails
from kalmetra.games.f1_25.fields import session_fields

SESSION_TYPES = {
    1: "practice-1", 2: "practice-2", 3: "practice-3", 4: "short-practice",
    5: "qualifying-1", 6: "qualifying-2", 7: "qualifying-3", 8: "short-qualifying", 9: "one-shot-qualifying",
    10: "sprint-shootout-1", 11: "sprint-shootout-2", 12: "sprint-shootout-3", 13: "short-sprint-shootout",
    14: "one-shot-sprint-shootout",
    15: "race", 16: "race-2", 17: "race-3",
    18: "time-trial",
}
TRACKS = {
    0: "melbourne", 2: "shanghai", 3: "sakhir", 4: "catalunya", 5: "monaco", 6: "montreal", 7: "silverstone",
    9: "hungaroring", 10: "spa", 11: "monza", 12: "singapore", 13: "suzuka", 14: "abu-dhabi", 15: "texas",
    16: "brazil", 17: "austria", 19: "mexico", 20: "baku", 26: "zandvoort", 27: "imola", 29: "jeddah",
    30: "miami", 31: "las-vegas", 32: "losail", 39: "silverstone-reverse", 40: "austria-reverse",
    41: "zandvoort-reverse", 42: "madrid",
}
CARS = {
    0: "f1-modern", 1: "f1-classic", 2: "f2", 3: "f1-generic", 4: "beta", 6: "esports", 8: "f1-world",
    9: "f1-elimination", 13: "f1-26",
}


def _category(session_type: int) -> SessionCategory:
    if 1 <= session_type <= 4:
        return SessionCategory.PRACTICE
    if 5 <= session_type <= 14:
        return SessionCategory.QUALIFYING
    if 15 <= session_type <= 17:
        return SessionCategory.RACE
    if session_type == 18:
        return SessionCategory.TIME_TRIAL
    return SessionCategory.UNKNOWN


class F125SessionClassifier:
    """Votes on every session packet: the first ones can still carry default values."""

    def __init__(self) -> None:
        self._votes: Counter[tuple[int, int, int, bool]] = Counter()

    def observe(self, packet: bytes) -> None:
        fields = session_fields(packet)
        if fields is not None:
            self._votes[(fields.session_type, fields.track, fields.formula, fields.online)] += 1

    def details(self) -> SessionDetails | None:
        if not self._votes:
            return None
        (session_type, track, formula, online), _ = self._votes.most_common(1)[0]
        return SessionDetails(
            category=_category(session_type),
            session_type=SESSION_TYPES.get(session_type, "unknown"),
            track=TRACKS.get(track, f"track-{track}"),
            online=online,
            extras=(("car", CARS.get(formula, f"car-{formula}")),),
        )
