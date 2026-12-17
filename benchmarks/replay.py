"""Replays a recording over UDP into a recorder process and measures packet loss, CPU and memory.

    python benchmarks/replay.py RECORDING.f1pcap --speed 10 --mode kalmetra
    python benchmarks/replay.py RECORDING.f1pcap --speed 10 --mode previous
    python benchmarks/replay.py RECORDING.f1pcap --care [--switch-interval 0.0005]

`--care` adds the Kalmetra Care alerts line to the recorder and reports the time from a packet reaching the
receiver to the alert rules having seen it (the software part of the time to a sound), with a silent sink.
`--sound` goes on to the real sound output, at volume zero, with eight more beeps a second, and reports the time
from the packet, or from the request, to its sound being handed over to the output.

`previous` reproduces the recorder Kalmetra replaces: an asyncio receiver that keeps every packet in RAM
and compresses only when the user saves.
"""

import argparse
import asyncio
import ctypes
import math
import multiprocessing as mp
import os
import queue
import random
import shutil
import socket
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from kalmetra.adapters.inbound.udp.packet_feed import UdpPacketFeed
from kalmetra.adapters.outbound.f1pcap.capture_format import F1PacketCapture
from kalmetra.adapters.outbound.f1pcap.recording_files import F1pcapRecordingSink, read_packets
from kalmetra.adapters.outbound.udp.packet_sender import UdpPacketSender
from kalmetra.application.replay import ReplayPlan, run_replay
from kalmetra.application.session_recorder import SessionRecorder
from kalmetra.adapters.process.low_priority import start_low_priority
from kalmetra.care.adapters.sound.playback_log import Outcome, PlaybackLog
from kalmetra.care.adapters.sound.sound_alert_sink import SoundAlertSink
from kalmetra.care.adapters.sound.sound_player import SoundPlayer
from kalmetra.care.adapters.sound.sounddevice_output import SounddeviceOutput
from kalmetra.care.adapters.sound.tones import Beep, render
from kalmetra.care.application.alert_announcer import AlertAnnouncer
from kalmetra.care.application.alert_rules import AlertRules
from kalmetra.care.application.care_loop import run_care_loop
from kalmetra.care.application.packet_queue import PacketQueue
from kalmetra.care.domain.alerts import Alert, Side, Topic
from kalmetra.games.f1_25.care_signals import F125SignalTranslator
from kalmetra.main import GAMES, start_recording_thread


def peak_memory_bytes() -> int:
    if sys.platform != "win32":
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("page_faults", ctypes.c_ulong)] + [
            (name, ctypes.c_size_t)
            for name in ("peak_working_set", "working_set", "a", "b", "c", "d", "pagefile", "peak_pagefile")
        ]

    kernel32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(ProcessMemoryCounters), ctypes.c_ulong]
    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
    return counters.peak_working_set


class SavedCounter:
    def __init__(self) -> None:
        self.packets = 0
        self.files: list[Path] = []

    def recording_started(self, key) -> None:
        pass

    def recording_saved(self, session) -> None:
        self.packets += session.packet_count
        self.files.append(Path(session.location))


class CountingSink:
    def __init__(self, then: SoundAlertSink | None = None) -> None:
        self.alerts = 0
        self._then = then

    def announce(self, alert) -> None:
        self.alerts += 1
        if self._then is not None:
            self._then.announce(alert)

    def end(self, topic) -> None:
        pass


class TimedAnnouncer:
    """The Care line as it runs in the recorder, noting how long each packet waited for it."""

    def __init__(self, sound: SoundAlertSink | None = None) -> None:
        self.sink = CountingSink(sound)
        self.waits: list[float] = []
        self._announcer = AlertAnnouncer(F125SignalTranslator(), AlertRules(self.sink))

    def handle(self, received_at: float, packet: bytes) -> None:
        self._announcer.handle(received_at, packet)
        self.waits.append(time.time() - received_at)

    def tick(self) -> None:
        self._announcer.tick()


class TimedOutput(SounddeviceOutput):
    """Notes when a sound was playing: an alert that comes then waits its turn, by design."""

    def __init__(self) -> None:
        super().__init__()
        self._sounds: list[tuple[float, float]] = []

    def write(self, samples: bytes) -> None:
        started = time.time()
        super().write(samples)
        if time.time() - started > 0.02:  # shorter ones are the silence in between
            self._sounds.append((started, time.time()))

    def was_free(self, at: float) -> bool:
        return not any(started < at < ended for started, ended in self._sounds)


class SoundLine:
    """The sound of the alerts at volume zero, kept busy with eight beeps a second."""

    def __init__(self) -> None:
        self._blip = render((Beep((1000.0,), 0.02),), Side.BOTH, 0)  # eight a second must fit one after another
        self._output = TimedOutput()
        self.player = SoundPlayer(self._output)
        self.player.log = PlaybackLog(size=1_000_000)
        self.sink = SoundAlertSink(self.player, volume=0)
        self._opened = None
        self._stop = threading.Event()
        self._beeps = threading.Thread(target=self._beep, daemon=True)

    def start(self) -> None:
        self.player.start()
        self._beeps.start()

    def close(self) -> None:
        self._stop.set()
        self._beeps.join()
        self.player.close()

    def report(self) -> dict:
        played = [event for event in self.player.log.latest() if event.outcome is Outcome.PLAYED]
        return {"sound_counts": {outcome.value: n for outcome, n in self.player.log.counts().items()},
                "sound_ms": percentiles([e.waited for e in played if self._output.was_free(e.alerted_at)]),
                "sound_busy_ms": percentiles([e.waited for e in played if not self._output.was_free(e.alerted_at)]),
                "sound_output": self._opened}

    def _beep(self) -> None:
        while not self._stop.wait(random.uniform(0.1, 0.15)):  # at any point of the output's own pace
            self._opened = self.player.opened or self._opened
            now = time.time()
            self.player.play(self._blip, Alert(Topic.START_LIGHTS, "", 1, now, now + 1.0))


def percentiles(seconds: list[float]) -> dict[str, float]:
    ordered = sorted(seconds) or [0.0]
    pick = lambda share: ordered[min(len(ordered) - 1, int(share * len(ordered)))] * 1000  # noqa: E731
    return {"p50": pick(0.50), "p95": pick(0.95), "p99": pick(0.99), "max": ordered[-1] * 1000}


def as_text(ms: dict[str, float]) -> str:
    return " ".join(f"{name}={value:.2f}" for name, value in ms.items())


def care_report(announcer: TimedAnnouncer, queue: PacketQueue) -> dict:
    return {"care_handled": len(announcer.waits), "care_dropped": queue.dropped,
            "care_alerts": announcer.sink.alerts, "care_ms": percentiles(announcer.waits)}


def record_with_kalmetra(output: Path, ready, stop: threading.Event, leftover: Path | None,
                         forward_port: int | None = None, care: bool = False,
                         switch_interval: float | None = None, sound: bool = False) -> dict:
    sound_line = SoundLine() if sound else None
    care_queue, care_stop = PacketQueue(), threading.Event()
    care_announcer = TimedAnnouncer(sound_line.sink if sound_line else None)
    if switch_interval is not None:
        sys.setswitchinterval(switch_interval)
    feed = UdpPacketFeed(port=0, bind_address="127.0.0.1", forward_port=forward_port,
                         tap=care_queue.offer if care else None)
    care_thread = threading.Thread(target=run_care_loop, args=(care_queue, care_announcer, care_stop), daemon=True)
    saved = SavedCounter()
    sink = F1pcapRecordingSink(output)
    if leftover is not None:
        shutil.copy(leftover, output / f"{leftover.stem}_leftover.f1pcap.part")
    leftovers = sink.interrupted_recordings()
    recorder = SessionRecorder(GAMES["f1_25"].build(), sink, saved)
    feed.start()
    loop, failures = start_recording_thread(feed, recorder)
    if care:
        care_thread.start()
    if sound_line:
        sound_line.start()
    ready(feed.port)
    recovery = start_low_priority(["recover", *map(str, leftovers)]) if leftovers else None
    stop.wait()
    if recovery is not None:
        recovery.wait()
    closing = time.perf_counter()
    feed.close()
    loop.join()
    care_stop.set()
    if care:
        care_thread.join()
    if sound_line:
        sound_line.close()
    if failures:
        raise failures[0]
    return {**(care_report(care_announcer, care_queue) if care else {}),
        **(sound_line.report() if sound_line else {}),
        "tap_errors": feed.tap_errors,
        "received": feed.received,
        "dropped": feed.dropped,
        "recorded": saved.packets,
        "outside_sessions": recorder.ignored_packets,
        "file_bytes": sum(f.stat().st_size for f in saved.files),
        "save_seconds": time.perf_counter() - closing,
    }


def record_like_previous_recorder(output: Path, ready, stop: threading.Event, leftover: Path | None) -> dict:
    capture, lock, counts = F1PacketCapture(compressed=True), threading.Lock(), {"received": 0, "dropped": 0}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setblocking(False)
    sock.bind(("127.0.0.1", 0))

    async def receive() -> None:
        loop = asyncio.get_running_loop()
        while True:
            try:
                packet, _ = await loop.sock_recvfrom(sock, 4096)
            except OSError:
                return
            counts["received"] += 1
            if lock.acquire(blocking=False):
                try:
                    capture.add(packet)
                finally:
                    lock.release()
            else:
                counts["dropped"] += 1

    receiver = threading.Thread(target=lambda: asyncio.run(receive()))
    receiver.start()
    ready(sock.getsockname()[1])
    stop.wait()
    sock.close()
    receiver.join(5)
    saving = time.perf_counter()
    with lock:
        _, count, size = capture.dumpToFile(str(output / "capture.f1pcap"))
    return {**counts, "recorded": count, "outside_sessions": 0, "file_bytes": size,
            "save_seconds": time.perf_counter() - saving}


class ForwardedCounter:
    """Another program on this computer, receiving what Kalmetra passes on."""

    def __init__(self) -> None:
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 * 1024 * 1024)
        self._socket.bind(("127.0.0.1", 0))
        self.port = self._socket.getsockname()[1]
        self.received = 0
        threading.Thread(target=self._count, daemon=True).start()

    def _count(self) -> None:
        while True:
            self._socket.recv(2048)
            self.received += 1


MODES = {"kalmetra": record_with_kalmetra, "previous": record_like_previous_recorder}


def recorder_process(mode: str, leftover: Path | None, port_queue, stop_event, results_queue,
                     forward_port: int | None = None, care: bool = False,
                     switch_interval: float | None = None, sound: bool = False) -> None:
    baseline = peak_memory_bytes()
    cpu_start, wall_start = os.times(), time.perf_counter()
    stop = threading.Event()
    threading.Thread(target=lambda: (stop_event.wait(), stop.set()), daemon=True).start()
    with tempfile.TemporaryDirectory() as output:
        extra = {"forward_port": forward_port} if forward_port else {}
        if care:
            extra.update(care=True, switch_interval=switch_interval, sound=sound)
        result = MODES[mode](Path(output), port_queue.put, stop, leftover, **extra)
    cpu_end = os.times()
    result.update(
        cpu_seconds=(cpu_end.user - cpu_start.user) + (cpu_end.system - cpu_start.system),
        wall_seconds=time.perf_counter() - wall_start,
        peak_memory=peak_memory_bytes(),
        baseline_memory=baseline,
    )
    results_queue.put(result)


def replay(recording: Path, port: int, speed: float, max_seconds: float | None) -> tuple[int, float]:
    first_received_at, game_seconds = None, 0.0

    def packets() -> Iterator[tuple[float, bytes]]:
        nonlocal first_received_at, game_seconds
        for received_at, packet in read_packets(recording):
            first_received_at = received_at if first_received_at is None else first_received_at
            if max_seconds is not None and received_at - first_received_at > max_seconds:
                return
            game_seconds = received_at - first_received_at
            yield received_at, packet

    with UdpPacketSender([("127.0.0.1", port)]) as sender:
        run_replay(packets, sender, ReplayPlan(rate=speed, max_pause=math.inf))
    if sender.failures:
        sys.exit(f"the replay could not send every packet, so this run measures nothing: {sender.last_errors}")
    return sender.sent, game_seconds


def wait_for_result(child: mp.Process, results_queue) -> dict:
    while True:
        try:
            return results_queue.get(timeout=1.0)
        except queue.Empty:
            if not child.is_alive():
                sys.exit(f"recorder process ended without a result (exit code {child.exitcode})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recording", type=Path)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--mode", choices=tuple(MODES), default="kalmetra")
    parser.add_argument("--max-seconds", type=float)
    parser.add_argument("--recover-while-recording", type=Path, metavar="RECORDING",
                        help="kalmetra mode: recover a copy of RECORDING as a crash leftover during the replay")
    parser.add_argument("--forward", action="store_true",
                        help="kalmetra mode: pass every packet on to another program, as when used alongside one")
    parser.add_argument("--care", action="store_true", help="kalmetra mode: also run the Kalmetra Care alerts line")
    parser.add_argument("--switch-interval", type=float, metavar="SECONDS",
                        help="with --care: Python's thread switch interval in the recorder (default 0.005)")
    parser.add_argument("--sound", action="store_true",
                        help="with --care: also play the alerts, at volume zero, and eight more beeps a second")
    args = parser.parse_args()
    if args.sound and not args.care:
        parser.error("--sound needs --care")
    other_program = ForwardedCounter() if args.forward else None

    port_queue, results_queue, stop_event = mp.Queue(), mp.Queue(), mp.Event()
    child = mp.Process(target=recorder_process,
                       args=(args.mode, args.recover_while_recording, port_queue, stop_event, results_queue,
                             other_program.port if other_program else None, args.care, args.switch_interval,
                             args.sound))
    child.start()
    try:
        sent, game_seconds = replay(args.recording, port_queue.get(timeout=30), args.speed, args.max_seconds)
        time.sleep(2.0)
    finally:
        stop_event.set()  # or the recorder would wait forever, and this program for it
    result = wait_for_result(child, results_queue)
    child.join()

    lost = sent - result["recorded"] - result["outside_sessions"]
    mib = 1024 * 1024
    growth = (result["peak_memory"] - result["baseline_memory"]) / mib
    print(f"mode={args.mode} recording={args.recording.name} speed={args.speed}x game_time={game_seconds:.0f}s")
    print(f"  packets: sent={sent} received={result['received']} queue_dropped={result['dropped']} "
          f"recorded={result['recorded']} outside_sessions={result['outside_sessions']} lost={lost}")
    print(f"  cpu: {result['cpu_seconds']:.1f}s over {result['wall_seconds']:.1f}s wall "
          f"({100 * result['cpu_seconds'] / result['wall_seconds']:.1f}% of one core), "
          f"save after session {result['save_seconds']:.1f}s")
    if other_program:
        print(f"  forwarded: other program received {other_program.received} of {sent}")
    if args.care:
        print(f"  care: handled={result['care_handled']} queue_dropped={result['care_dropped']} "
              f"alerts={result['care_alerts']} tap_errors={result['tap_errors']}")
        print(f"  care packet to rules (ms): {as_text(result['care_ms'])}")
    if args.sound:
        print(f"  sound: {result['sound_counts']} on {result['sound_output']}")
        print(f"  request to output (ms), nothing playing: {as_text(result['sound_ms'])}")
        print(f"  request to output (ms), behind another sound: {as_text(result['sound_busy_ms'])}")
    print(f"  memory: peak {result['peak_memory'] / mib:.0f} MiB, growth {growth:.0f} MiB")
    print(f"  file: {result['file_bytes'] / mib:.1f} MiB "
          f"({result['file_bytes'] / mib / (game_seconds / 3600):.0f} MiB per game hour)")


if __name__ == "__main__":
    main()
