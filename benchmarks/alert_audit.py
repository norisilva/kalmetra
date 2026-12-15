"""Runs the Kalmetra Care alerts over recordings, on the recording's own clock, and reports what would be announced.

    python benchmarks/alert_audit.py RECORDING.f1pcap [RECORDING.f1pcap ...] [--list] [--only yellow_flag]

Reads the recordings only, and never the packet with the drivers' names.
"""

import argparse
import struct
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from kalmetra.adapters.outbound.f1pcap.recording_files import read_packets
from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.games.f1_25.care_signals import F125SignalTranslator
from kalmetra.games.f1_25.packets import LapData, PacketHeader

TICK_SECONDS = 0.05  # as in the recorder
LONGEST_PAUSE_TICKED = 5.0  # past this the rules are already silent
SESSION_PACKET, LAP_DATA_PACKET = 1, 2
HEADER_BYTES = PacketHeader.PACKET_LEN


@dataclass
class Session:
    kind: int
    formula: int
    online: bool
    seconds: float = 0.0
    alerts: list[tuple[float, int, int, str, dict]] = field(default_factory=list)


class Audit:
    """The sink of the alerts: files each one under the session it came from."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sessions: dict[int, Session] = {}
        self.packet_costs: list[float] = []
        self._uid = self._frame = self._lap = 0
        self._started_at: float | None = None
        self._last_lap_data: float | None = None
        self._announcer = AlertAnnouncer(F125SignalTranslator(), AlertRules(self), clock=lambda: self.now)

    def announce(self, alert) -> None:
        name = alert.text_key.removeprefix("care.alert.")
        session = self.sessions.setdefault(self._uid, Session(0, 0, False))
        session.alerts.append((self.now - self._started_at, self._lap, self._frame, name, alert.params))

    def end(self, topic) -> None:
        pass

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
        elif packet_id == LAP_DATA_PACKET and player < 24:
            self._lap = body[player * LapData.PACKET_LEN_24 + 33]
            if self._uid in self.sessions and self._last_lap_data and self.now - self._last_lap_data < 0.5:
                self.sessions[self._uid].seconds += self.now - self._last_lap_data
            self._last_lap_data = self.now


def report(recording: Path, audit: Audit, listed: bool, only: set[str]) -> None:
    print(f"## {recording.name}")
    for session in audit.sessions.values():
        minutes = session.seconds / 60
        print(f"  session type={session.kind} formula={session.formula} online={session.online} minutes={minutes:.1f}")
        by_name = defaultdict(list)
        for alert in session.alerts:
            by_name[alert[3]].append(alert)
        for name, count in Counter(alert[3] for alert in session.alerts).most_common():
            rate = f"{count / minutes:.2f} a minute" if minutes > 0.5 else ""
            print(f"    {name:22s}{count:4d}  {rate}")
            if listed and (not only or name in only):
                for seconds, lap, frame, _, params in by_name[name]:
                    print(f"        {seconds:8.1f}s lap {lap} frame {frame} {params or ''}")
    costs = sorted(audit.packet_costs)
    recorded = audit.now - audit._started_at
    print(f"  cost: mean {sum(costs) / len(costs) * 1e6:.1f} us, worst 1% from {costs[int(len(costs) * .99)] * 1e6:.1f} us, "
          f"{100 * sum(costs) / recorded:.2f}% of one core in game time, {len(costs)} packets")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recordings", type=Path, nargs="+")
    parser.add_argument("--list", action="store_true", help="also show each alert with its time, lap and frame")
    parser.add_argument("--only", action="append", default=[], metavar="ALERT", help="with --list: just this alert")
    args = parser.parse_args()
    for recording in args.recordings:
        audit = Audit()
        audit.run(recording)
        report(recording, audit, args.list, set(args.only))


if __name__ == "__main__":
    main()
