"""Measures the time from an alert of the recorder to a page that follows the alerts of the API.

    python benchmarks/live_alerts.py [--busy] [--keep-idle] [--pages 1] [--seconds 20]

`--busy` keeps every processor core working at normal priority, as a heavy game does.
`--keep-idle` holds the API at idle priority, to see what raising it while somebody follows the alerts is worth.
"""

import argparse
import json
import multiprocessing as mp
import os
import random
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from http.client import HTTPConnection

from kalmetra.adapters.process.low_priority import low_priority_launch, start_low_priority
from kalmetra.care.adapters.live.board_sender import BoardSender
from kalmetra.care.domain.alerts import Alert, Topic


NEVER_RAISED = """
import sys
from kalmetra.adapters.process import low_priority
low_priority.restore_own_priority = lambda: None
from kalmetra.main import main
main(sys.argv[1:])
"""


def start_api(arguments: list[str], environment: dict[str, str], keep_idle: bool) -> subprocess.Popen:
    if not keep_idle:
        return start_low_priority(arguments, environment)
    return subprocess.Popen([sys.executable, "-c", NEVER_RAISED, *arguments], env=environment,
                            creationflags=low_priority_launch(arguments)[1])


def keep_busy() -> None:
    while True:
        pass


def follow(port: int, received: dict[int, float], ready: threading.Event) -> None:
    connection = HTTPConnection("127.0.0.1", port)
    connection.request("GET", "/v1/care/alerts/stream")
    response = connection.getresponse()
    try:
        while line := response.readline():
            if line.startswith(b"data: "):
                for alert in json.loads(line[6:])["alerts"]:
                    received.setdefault(alert["params"]["count"], time.perf_counter())
                ready.set()
    except OSError:
        pass  # the API was closed at the end


def wait_until_served(port: int) -> None:
    for _ in range(600):
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            return
        except OSError:
            time.sleep(0.1)
    raise SystemExit("the API did not start")


def measure(port: int, seconds: float, pages: int) -> tuple[int, list[float]]:
    """How many alerts were sent, and how many milliseconds each one that arrived took."""
    arrivals: list[dict[int, float]] = [{} for _ in range(pages)]
    for received in arrivals:
        ready = threading.Event()
        threading.Thread(target=follow, args=(port, received, ready), daemon=True).start()
        ready.wait(60)
    sender, sent = BoardSender(port), {}
    started = time.perf_counter()
    while time.perf_counter() - started < seconds:
        number, now = len(sent), time.time()
        sent[number] = time.perf_counter()
        sender.announce(Alert(Topic.START_LIGHTS, "care.alert.start_light", 1, now, now + 0.2,
                              params={"count": number}))
        time.sleep(random.uniform(0.05, 0.25))
    time.sleep(2)
    sender.close()
    waits = (at - sent[number] for received in arrivals for number, at in received.items())
    return len(sent) * pages, sorted(wait * 1000 for wait in waits)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--busy", action="store_true")
    parser.add_argument("--keep-idle", action="store_true")
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=20)
    options = parser.parse_args()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        environment = {**os.environ, "LOCALAPPDATA": directory, "XDG_DATA_HOME": directory}
        api = start_api(["api", "--port", str(port), "--data-dir", directory], environment, options.keep_idle)
        load = [mp.Process(target=keep_busy, daemon=True) for _ in range(2 * os.cpu_count() if options.busy else 0)]
        try:
            wait_until_served(port)
            for process in load:
                process.start()
            time.sleep(3 if load else 0)  # until all of them are working
            asked, waits = measure(port, options.seconds, options.pages)
        finally:
            for process in load:
                process.terminate()
            api.terminate()
            api.wait()
    if len(waits) < 2:
        raise SystemExit(f"{len(waits)} of {asked} alerts arrived")
    print(f"{len(waits)} of {asked} alerts arrived; ms: median {statistics.median(waits):.1f},"
          f" p95 {waits[int(len(waits) * 0.95)]:.1f}, p99 {waits[int(len(waits) * 0.99)]:.1f}, worst {waits[-1]:.1f}")


if __name__ == "__main__":
    main()
