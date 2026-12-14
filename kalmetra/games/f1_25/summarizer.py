from collections import Counter

from kalmetra.domain.history import CarSummary, LapSummary, SessionSummary
from kalmetra.games.f1_25 import fields
from kalmetra.games.f1_25.fields import FinalResult, LapRecord, Participant
from kalmetra.games.f1_25.packets import F1PacketType

_FIRST_RUNNING_STATUS = 2  # 0 invalid, 1 inactive
_FINISHED_STATUS = 3
_TIME_TRIAL_MODE = 5
GAME_MODES = {
    4: "grand-prix-23", 5: "time-trial", 6: "splitscreen", 7: "online-custom", 15: "online-weekly-event",
    17: "story-mode-braking-point", 27: "my-team-career-25", 28: "driver-career-25", 29: "career-25-online",
    30: "challenge-career-25", 75: "story-mode-apxgp", 127: "benchmark",
}
RESULTS = {
    0: "invalid", 1: "inactive", 2: "active", 3: "finished", 4: "did-not-finish", 5: "disqualified",
    6: "not-classified", 7: "retired",
}


class _LapTracker:
    """The game's lap number, except right after the line: other cars' numbers arrive 0.2 to 0.3 s late (measured)."""

    def __init__(self) -> None:
        self._reported: int | None = None
        self._last_distance = 0.0
        self._crossed = False

    def lap(self, distance: float, reported: int, track_length: int | None) -> int:
        if reported != self._reported:
            self._crossed = False
        elif track_length:
            if self._last_distance - distance > track_length / 2:
                self._crossed = True
            elif distance - self._last_distance > track_length / 2:
                self._crossed = False  # back over the line, as after a flashback
        self._reported, self._last_distance = reported, distance
        return reported + 1 if self._crossed else reported


class F125SessionSummarizer:
    def __init__(self) -> None:
        self._facts: Counter[tuple[int, int, int]] = Counter()
        self._online: Counter[bool] = Counter()
        self._track_length: int | None = None
        self._player_cars: Counter[int] = Counter()
        self._trackers: dict[int, _LapTracker] = {}
        self._current_laps: dict[int, int] = {}
        self._top_speeds: dict[tuple[int, int], int] = {}
        self._participants: dict[int, Participant] = {}
        self._cars_driven_by_people: set[int] = set()
        self._results: list[FinalResult] = []
        self._histories: dict[int, list[LapRecord]] = {}
        self._handlers = {
            F1PacketType.SESSION.value: self._on_session,
            F1PacketType.LAP_DATA.value: self._on_lap_data,
            F1PacketType.CAR_TELEMETRY.value: self._on_telemetry,
            F1PacketType.PARTICIPANTS.value: self._on_participants,
            F1PacketType.FINAL_CLASSIFICATION.value: self._on_final_results,
            F1PacketType.SESSION_HISTORY.value: self._on_history,
        }

    def observe(self, packet: bytes) -> None:
        handler = self._handlers.get(fields.packet_id(packet))
        if handler is not None:
            handler(packet)

    def _on_session(self, packet: bytes) -> None:
        session = fields.session_fields(packet)
        if session is None:
            return
        self._facts[(session.total_laps, session.game_mode, session.ai_difficulty)] += 1
        self._online[session.online] += 1
        if session.track_length:
            self._track_length = session.track_length

    def _on_lap_data(self, packet: bytes) -> None:
        positions = fields.lap_positions(packet)
        if positions:
            self._player_cars[fields.player_car(packet)] += 1
        for position in positions:
            if position.result_status < _FIRST_RUNNING_STATUS:
                continue
            tracker = self._trackers.setdefault(position.car, _LapTracker())
            self._current_laps[position.car] = tracker.lap(
                position.lap_distance, position.lap_number, self._track_length
            )

    def _on_telemetry(self, packet: bytes) -> None:
        for car, speed in enumerate(fields.car_speeds(packet)):
            lap = self._current_laps.get(car)
            if lap is not None and speed > self._top_speeds.get((car, lap), -1):
                self._top_speeds[(car, lap)] = speed

    def _on_participants(self, packet: bytes) -> None:
        found = fields.participants(packet)
        if found:
            # The active car count changes during a session (measured 22, 21, 20): keep every car once seen.
            self._participants.update((participant.car, participant) for participant in found)
            # The AI takes over the car of a person who leaves, and keeps that person's name.
            self._cars_driven_by_people.update(p.car for p in found if not p.ai or p.network_human)
            self._player_cars[fields.player_car(packet)] += 1

    def _on_final_results(self, packet: bytes) -> None:
        self._results = fields.final_results(packet) or self._results

    def _on_history(self, packet: bytes) -> None:
        history = fields.lap_history(packet)
        if history is not None:
            car, laps = history
            self._histories[car] = laps

    def summary(self) -> SessionSummary:
        return SessionSummary(
            finished=bool(self._results),
            cars=self._cars(),
            laps=tuple(
                LapSummary(car, lap.lap_number, lap.lap_time_ms, lap.sector_times_ms, lap.valid,
                           self._top_speeds.get((car, lap.lap_number)))
                for car, laps in sorted(self._histories.items())
                for lap in laps
            ),
            extras=self._extras(),
        )

    def _cars(self) -> tuple[CarSummary, ...]:
        player = self._player_cars.most_common(1)[0][0] if self._player_cars else None
        participants = self._participants
        # Online, an AI car may be one taken over from a person in an earlier recording of the session.
        names_ai = not self._is_online()
        results = {r.car: r for r in self._results}
        cars = []
        for index in sorted(participants.keys() | results.keys() | self._histories.keys()):
            participant, result = participants.get(index), results.get(index)
            is_player = index == player
            is_ai = participant is not None and index not in self._cars_driven_by_people
            cars.append(CarSummary(
                car_index=index,
                is_player=is_player,
                is_ai=is_ai,
                driver_name=participant.name if participant and (is_player or is_ai and names_ai) else None,
                team=str(participant.team) if participant else None,
                final_position=result.position if result else None,
                grid_position=result.grid if result else None,
                laps_completed=result.laps if result else None,
                best_lap_ms=(result.best_lap_ms or None) if result else None,  # 0 without a complete lap
                # Only a finished car's time compares: the game sends a partial one for the others (measured).
                total_time_ms=result.race_time_ms if result and result.status == _FINISHED_STATUS else None,
                penalty_ms=result.penalty_ms if result else None,
                result=RESULTS.get(result.status, f"result-{result.status}") if result else None,
            ))
        return tuple(cars)

    def _is_online(self) -> bool:
        return bool(self._online) and self._online.most_common(1)[0][0]

    def _extras(self) -> tuple[tuple[str, str], ...]:
        extras = []
        if self._facts:
            total_laps, game_mode, ai_difficulty = self._facts.most_common(1)[0][0]
            extras.append(("game_mode", GAME_MODES.get(game_mode, f"game-mode-{game_mode}")))
            if not self._is_online() and game_mode != _TIME_TRIAL_MODE:
                extras.append(("ai_difficulty", str(ai_difficulty)))
            if total_laps:
                extras.append(("total_laps", str(total_laps)))
        return (*extras, ("packet_format", str(fields.PACKET_FORMAT)))
