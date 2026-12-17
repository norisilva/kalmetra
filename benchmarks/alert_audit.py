"""Runs the Kalmetra Care alerts over recordings, on the recording's own clock, and reports what would be announced.

    python benchmarks/alert_audit.py RECORDING.f1pcap [RECORDING.f1pcap ...] [--list] [--only yellow_flag]

Reads the recordings only, and never the packet with the drivers' names.
"""

import argparse
import math
import struct
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

from kalmetra.adapters.outbound.f1pcap.recording_files import read_packets
from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.care.application.alert_switches import AlertSwitches
from kalmetra.care.application.profiles import PROFILES
from kalmetra.care.domain.alerts import Side, Topic
from kalmetra.games.f1_25.care_signals import F125SignalTranslator
from kalmetra.games.f1_25.packets import CarMotionData, LapData, PacketHeader

TICK_SECONDS = 0.05  # as in the recorder
LONGEST_PAUSE_TICKED = 5.0  # past this the rules are already silent
MOTION_PACKET, SESSION_PACKET, LAP_DATA_PACKET, EVENT_PACKET = 0, 1, 2, 3
HEADER_BYTES = PacketHeader.PACKET_LEN
CARS = 24
SESSIONS_OF_GHOSTS = {9, 14, 18}  # one-shot qualifying and shootout, time trial
OVERTAKE_WINDOW = 3.0  # seconds before the game tells of an overtake in which the cars were side by side
SIDE_BY_SIDE_AHEAD, SIDE_BY_SIDE_ASIDE = 3.0, 6.0  # metres


@dataclass
class Overtake:
    at: float
    other: int
    aside: float | None = None  # when the two were level; None when they never were
    alerted: bool = False  # on the side where the other car was


@dataclass
class Session:
    kind: int
    formula: int
    online: bool
    seconds: float = 0.0
    alerts: list[tuple[float, int, int, str, dict]] = field(default_factory=list)
    overtakes: list[Overtake] = field(default_factory=list)
    alongside: list[list] = field(default_factory=list)  # when each one began and ended, and its side


class Audit:
    """The sink of the alerts: files each one under the session it came from."""

    def __init__(self, switches: AlertSwitches = AlertSwitches()) -> None:
        self.now = 0.0
        self.sessions: dict[int, Session] = {}
        self.packet_costs: list[float] = []
        self._uid = self._frame = self._lap = 0
        self._started_at: float | None = None
        self._last_lap_data: float | None = None
        self._near: deque[tuple[float, dict[int, tuple[float, float]]]] = deque(maxlen=400)
        self._racing: set[int] = set()
        self._announcer = AlertAnnouncer(F125SignalTranslator(), AlertRules(self, switches), clock=lambda: self.now)

    def announce(self, alert) -> None:
        name = alert.text_key.removeprefix("care.alert.")
        session = self.sessions.setdefault(self._uid, Session(0, 0, False))
        session.alerts.append((self.now - self._started_at, self._lap, self._frame, name, alert.params))
        if alert.topic is Topic.CAR_ALONGSIDE:
            last = session.alongside[-1] if session.alongside else None
            if last and last[1] == math.inf:
                if last[2] is alert.side:
                    return  # only repeats
                last[1] = self.now
            session.alongside.append([self.now, math.inf, alert.side])

    def end(self, topic) -> None:
        if topic is Topic.CAR_ALONGSIDE:
            for session in self.sessions.values():
                for times in session.alongside[-1:]:
                    times[1] = min(times[1], self.now)

    def run(self, recording: Path) -> None:
        for received_at, packet in read_packets(recording):
            if self._started_at is None:
                self._started_at = self.now = received_at
            self._tick_until(received_at)
            self._note_context(packet)
            started = time.perf_counter()
            self._announcer.handle(received_at, packet)
            self.packet_costs.append(time.perf_counter() - started)

    def _tick_until(self, received_at: float) -> None:
        ticks_end = min(received_at, self.now + LONGEST_PAUSE_TICKED)
        while self.now + TICK_SECONDS < ticks_end:
            self.now += TICK_SECONDS
            self._announcer.tick()
        self.now = received_at
        self._announcer.tick()

    def _note_context(self, packet: bytes) -> None:
        packet_id, self._uid = struct.unpack_from("<BQ", packet, 6)
        self._frame = struct.unpack_from("<I", packet, 19)[0]
        body, player = packet[HEADER_BYTES:], packet[27]
        if self._uid == 0:
            return
        if packet_id == SESSION_PACKET:
            session = self.sessions.setdefault(self._uid, Session(0, 0, False))
            session.kind, session.formula, session.online = body[6], body[8], bool(body[125])
        elif packet_id == MOTION_PACKET and player < CARS:
            self._note_near_cars(body, player)
        elif packet_id == EVENT_PACKET and body[:4] == b"OVTK" and player in body[4:6]:
            self._note_overtake(body[5] if body[4] == player else body[4], player)
        elif packet_id == LAP_DATA_PACKET and player < CARS:
            self._racing = {car for car in range(CARS)
                            if body[car * LapData.PACKET_LEN_24 + 34] == 0 and body[car * LapData.PACKET_LEN_24 + 45] == 2}
            self._lap = body[player * LapData.PACKET_LEN_24 + 33]
            if self._uid in self.sessions and self._last_lap_data and self.now - self._last_lap_data < 0.5:
                self.sessions[self._uid].seconds += self.now - self._last_lap_data
            self._last_lap_data = self.now

    def _note_near_cars(self, body: bytes, player: int) -> None:
        """Where the others are from the driver's seat, worked out here too: this is what checks the alert."""
        x, _, z = struct.unpack_from("<3f", body, player * CarMotionData.PACKET_LEN_2026)
        ahead_x, _, ahead_z, right_x, _, right_z = (
            part / 32767 for part in struct.unpack_from("<6h", body, player * CarMotionData.PACKET_LEN_2026 + 24))
        near = {}
        for car in self._racing - {player}:
            other_x, _, other_z = struct.unpack_from("<3f", body, car * CarMotionData.PACKET_LEN_2026)
            dx, dz = other_x - x, other_z - z
            if abs(dx) + abs(dz) < 60:
                near[car] = (dx * right_x + dz * right_z, dx * ahead_x + dz * ahead_z)
        self._near.append((self.now, near))

    def _note_overtake(self, other: int, player: int) -> None:
        if not {other, player} <= self._racing:
            return
        level = [(abs(near[other][1]), near[other][0]) for at, near in self._near
                 if at >= self.now - OVERTAKE_WINDOW and other in near]
        overtake = Overtake(self.now, other)
        if level and min(level)[0] < SIDE_BY_SIDE_AHEAD:
            overtake.aside = min(level)[1]
        session = self.sessions[self._uid]
        if overtake.aside is not None:
            side = Side.LEFT if overtake.aside < 0 else Side.RIGHT
            overtake.alerted = any(ended >= self.now - OVERTAKE_WINDOW and told in (side, Side.BOTH)
                                   for _, ended, told in session.alongside)
        session.overtakes.append(overtake)


def report_alongside(session: Session) -> None:
    if session.kind in SESSIONS_OF_GHOSTS:
        print(f"    cars alongside: {len(session.alongside)} times; the others are ghosts here, so it should be 0")
        return
    beside = [overtake for overtake in session.overtakes
              if overtake.aside is not None and abs(overtake.aside) <= SIDE_BY_SIDE_ASIDE]
    shortest = min((ended - began for began, ended, _ in session.alongside), default=0)
    print(f"    overtakes of the driver: {len(session.overtakes)}, side by side: {len(beside)}, "
          f"alerted on the correct side: {sum(overtake.alerted for overtake in beside)}, through each other (under 1.5 m, not alerted): "
          f"{sum(not overtake.alerted and abs(overtake.aside) < 1.5 for overtake in beside)}")
    print(f"    cars alongside: {len(session.alongside)} times, the shortest {shortest:.2f} s")


def report(recording: Path, audit: Audit, listed: bool, only: set[str]) -> None:
    print(f"## {recording.name}")
    for session in audit.sessions.values():
        minutes = session.seconds / 60
        print(f"  session type={session.kind} formula={session.formula} online={session.online} minutes={minutes:.1f}")
        by_name = defaultdict(list)
        for alert in session.alerts:
            by_name[alert[3]].append(alert)
        if minutes > 0.5:
            print(f"    {'every alert':22s}{len(session.alerts):4d}  {len(session.alerts) / minutes:.2f} a minute")
        for name, count in Counter(alert[3] for alert in session.alerts).most_common():
            rate = f"{count / minutes:.2f} a minute" if minutes > 0.5 else ""
            print(f"    {name:22s}{count:4d}  {rate}")
            if listed and (not only or name in only):
                for seconds, lap, frame, _, params in by_name[name]:
                    print(f"        {seconds:8.1f}s lap {lap} frame {frame} {params or ''}")
        report_alongside(session)
    costs = sorted(audit.packet_costs)
    recorded = audit.now - audit._started_at
    print(f"  cost: mean {sum(costs) / len(costs) * 1e6:.1f} us, worst 1% from {costs[int(len(costs) * .99)] * 1e6:.1f} us, "
          f"{100 * sum(costs) / recorded:.2f}% of one core in game time, {len(costs)} packets")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recordings", type=Path, nargs="+")
    parser.add_argument("--list", action="store_true", help="also show each alert with its time, lap and frame")
    parser.add_argument("--only", action="append", default=[], metavar="ALERT", help="with --list: just this alert")
    parser.add_argument("--profile", choices=list(PROFILES), default="more_sound", help="as someone who chose it")
    args = parser.parse_args()
    for recording in args.recordings:
        audit = Audit(AlertSwitches.wanted(PROFILES[args.profile]))
        audit.run(recording)
        report(recording, audit, args.list, set(args.only))


if __name__ == "__main__":
    main()
