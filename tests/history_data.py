from datetime import datetime, timezone

from kalmetra.domain.history import CarSummary, IndexedSession, LapSummary, SessionKey, SessionSummary
from kalmetra.domain.recording import SessionCategory, SessionDetails

BASE = datetime(2026, 12, 13, 17, 0, tzinfo=timezone.utc).timestamp()


def session(label: str, minutes: int, track: str = "jeddah", online: bool = False, finished: bool = True,
            category: SessionCategory = SessionCategory.RACE) -> IndexedSession:
    started = BASE + minutes * 60 + 0.25
    return IndexedSession(
        game_id="f1_25", session_label=label, started_at=started, ended_at=started + 600, packet_count=1000,
        details=SessionDetails(category, category.value, track, online, extras=(("car", "f1-26"),)),
        summary=SessionSummary(
            finished=finished,
            cars=(CarSummary(1, False, True, "LECLERC", "477"), CarSummary(0, True, False, "Owner", "476", 1)),
            laps=(LapSummary(1, 1, 92000, (30000, 31000, 31000), True, 301),
                  LapSummary(0, 2, 91000, (30000, 30500, 30500), False),
                  LapSummary(0, 1, 91500, (30000, 31000, 30500), True, 310)),
            extras=(("total_laps", "5"),),
        ),
    )


def key_of(label: str, minutes: int) -> SessionKey:
    return SessionKey("f1_25", label, round((BASE + minutes * 60 + 0.25) * 1000))
