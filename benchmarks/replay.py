"""Replays a recording over UDP into a recorder process and measures packet loss, CPU and memory.

    python benchmarks/replay.py RECORDING.f1pcap --speed 10 --mode kalmetra
    python benchmarks/replay.py RECORDING.f1pcap --speed 10 --mode previous

`previous` reproduces the recorder Kalmetra replaces: an asyncio receiver that keeps every packet in RAM
and compresses only when the user saves.
"""

import argparse
import asyncio
import ctypes
import multiprocessing as mp
import os
import queue
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

from kalmetra.adapters.inbound.udp.packet_feed import UdpPacketFeed
from kalmetra.adapters.outbound.f1pcap.capture_format import F1PacketCapture
from kalmetra.adapters.outbound.f1pcap.recording_files import F1pcapRecordingSink, read_packets
from kalmetra.application.session_recorder import SessionRecorder
from kalmetra.adapters.process.low_priority import start_low_priority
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


def record_with_kalmetra(output: Path, ready, stop: threading.Event, leftover: Path | None,
                         forward_port: int | None = None) -> dict:
    feed = UdpPacketFeed(port=0, bind_address="127.0.0.1", forward_port=forward_port)
    saved = SavedCounter()
    sink = F1pcapRecordingSink(output)
    if leftover is not None:
        shutil.copy(leftover, output / f"{leftover.stem}_leftover.f1pcap.part")
    leftovers = sink.interrupted_recordings()
    recorder = SessionRecorder(GAMES["f1_25"].build(), sink, saved)
    feed.start()
    loop, failures = start_recording_thread(feed, recorder)
    ready(feed.port)
    recovery = start_low_priority(["recover", *map(str, leftovers)]) if leftovers else None
    stop.wait()
    if recovery is not None:
        recovery.wait()
    closing = time.perf_counter()
    feed.close()
    loop.join()
    if failures:
        raise failures[0]
    return {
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
                     forward_port: int | None = None) -> None:
    baseline = peak_memory_bytes()
    cpu_start, wall_start = os.times(), time.perf_counter()
    stop = threading.Event()
    threading.Thread(target=lambda: (stop_event.wait(), stop.set()), daemon=True).start()
    with tempfile.TemporaryDirectory() as output:
        extra = {"forward_port": forward_port} if forward_port else {}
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
    sent, first_received_at, game_seconds = 0, None, 0.0
    started = time.perf_counter()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        for received_at, packet in read_packets(recording):
            first_received_at = received_at if first_received_at is None else first_received_at
            game_seconds = received_at - first_received_at
            if max_seconds is not None and game_seconds > max_seconds:
                break
            delay = game_seconds / speed - (time.perf_counter() - started)
            if delay > 0.001:
                time.sleep(delay)
            sender.sendto(packet, ("127.0.0.1", port))
            sent += 1
    return sent, game_seconds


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
    args = parser.parse_args()
    other_program = ForwardedCounter() if args.forward else None

    port_queue, results_queue, stop_event = mp.Queue(), mp.Queue(), mp.Event()
    child = mp.Process(target=recorder_process,
                       args=(args.mode, args.recover_while_recording, port_queue, stop_event, results_queue,
                             other_program.port if other_program else None))
    child.start()
    sent, game_seconds = replay(args.recording, port_queue.get(timeout=30), args.speed, args.max_seconds)
    time.sleep(2.0)
    stop_event.set()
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
    print(f"  memory: peak {result['peak_memory'] / mib:.0f} MiB, growth {growth:.0f} MiB")
    print(f"  file: {result['file_bytes'] / mib:.1f} MiB "
          f"({result['file_bytes'] / mib / (game_seconds / 3600):.0f} MiB per game hour)")


if __name__ == "__main__":
    main()
