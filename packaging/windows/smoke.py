"""Checks the sound of the portable program, opens it as a double click does, checks the recorder, its helpers and the
dashboard, then stops it with Ctrl+Break, which takes the same way out as closing its window, and checks nothing is
left running or unpacked.

    python packaging/windows/smoke.py dist/Kalmetra.exe
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from importlib.metadata import version
from pathlib import Path

DASHBOARD = "http://127.0.0.1:8720"


def wait_for(check, seconds: float = 90.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except OSError:
            pass
        time.sleep(0.5)
    raise SystemExit(f"timed out waiting for {check.__name__}")


def get(path: str) -> bytes:
    with urllib.request.urlopen(DASHBOARD + path, timeout=10) as response:
        return response.read()


def check_sound(program: Path) -> None:
    """A build machine may have no sound output; the library that plays it must be in the program all the same."""
    test = subprocess.run([str(program), "care", "sound-test", "--volume", "0", "--lang", "en"],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    print(test.stdout)
    assert "Playing on: " in test.stdout or "Could not play sound: " in test.stdout, test.stdout + test.stderr


def main(program: Path) -> None:
    check_sound(program)
    with tempfile.TemporaryDirectory() as home_text:
        home = Path(home_text)
        unpack = home / "temp"
        unpack.mkdir()
        opener = home / "opener.py"
        opener.write_text("import json, os, pathlib, sys\npathlib.Path(__file__).with_name('opened.txt').write_text("
                          "json.dumps([sys.argv[1], sorted(name for name in os.environ if name.startswith('_PYI_'))]))\n")
        environment = dict(os.environ, LOCALAPPDATA=str(home), TEMP=str(unpack), TMP=str(unpack), KALMETRA_LANG="en",
                           BROWSER=f'"{Path(sys.executable).as_posix()}" "{opener.as_posix()}" %s')
        output = home / "output.txt"
        with open(output, "w", encoding="utf-8") as console:
            running = subprocess.Popen([str(program)], env=environment, stdout=console, stderr=subprocess.STDOUT,
                                       creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        try:
            def dashboard_info():
                return json.loads(get("/v1/info"))

            def history_created():
                return (home / "Kalmetra" / "recordings" / "kalmetra.db").exists()

            def browser_opened():
                return (home / "opened.txt").exists() and (home / "opened.txt").read_text()

            info = wait_for(dashboard_info, seconds=60.0)  # later than that, Kalmetra gives up on opening the page
            assert info["version"] == version("kalmetra"), info
            assert b'<div id="root">' in get("/"), "the dashboard page is missing"
            assert "pt-BR" in json.loads(get("/v1/locales"))["languages"], "the language files are missing"
            wait_for(history_created)
            wait_for(browser_opened)
            url, inherited = json.loads((home / "opened.txt").read_text())
            assert url == DASHBOARD + "/", url
            assert not inherited, f"the browser got the packaged program's variables: {inherited}"
            unpacked = list(unpack.iterdir())
            assert len(unpacked) == 1, f"the helpers unpacked the program again: {unpacked}"

            os.kill(running.pid, signal.CTRL_BREAK_EVENT)
            assert running.wait(timeout=20) == 0, f"stopped with exit code {running.returncode}"

            def dashboard_stopped():
                try:
                    get("/v1/info")
                except OSError:
                    return True
                return False

            wait_for(dashboard_stopped, seconds=15)
            left = list(unpack.iterdir())
            assert not left, f"left unpacked: {left}"
        finally:
            if running.poll() is None:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(running.pid)], capture_output=True)
            time.sleep(1)  # lets the stopped processes release the folder before it is removed
            print(output.read_text(encoding="utf-8"))
        print(f"Kalmetra {info['version']}: recorder, history and dashboard started and stopped cleanly, from {program}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
