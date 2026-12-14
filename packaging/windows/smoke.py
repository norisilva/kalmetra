"""Opens the built program as a double click does, checks the recorder, its helpers and the dashboard, then closes
its window as a user does and checks everything stops.

    python packaging/windows/smoke.py dist/Kalmetra/Kalmetra.exe
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from importlib.metadata import version
from pathlib import Path

DASHBOARD = "http://127.0.0.1:8720"
CLOSE_WINDOW = """
import ctypes, sys
kernel32, user32 = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
kernel32.FreeConsole()
if not kernel32.AttachConsole(int(sys.argv[1])):
    sys.exit("could not attach to the program's console")
kernel32.GetConsoleWindow.restype = ctypes.c_void_p
user32.PostMessageW.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p)
window = kernel32.GetConsoleWindow()
kernel32.FreeConsole()  # detached first: closing the window would end every process still attached to it
if not window or not user32.PostMessageW(window, 0x0010, None, None):  # WM_CLOSE, as the window's X button
    sys.exit("could not close the program's window")
"""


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
    with urllib.request.urlopen(DASHBOARD + path, timeout=3) as response:
        return response.read()


def main(program: Path) -> None:
    with tempfile.TemporaryDirectory() as home_text:
        home = Path(home_text)
        opener = home / "opener.py"
        opener.write_text("import pathlib, sys\npathlib.Path(__file__).with_name('opened.txt').write_text(sys.argv[1])\n")
        environment = dict(os.environ, LOCALAPPDATA=str(home), KALMETRA_LANG="en",
                           BROWSER=f'"{Path(sys.executable).as_posix()}" "{opener.as_posix()}" %s')
        running = subprocess.Popen([str(program)], env=environment, creationflags=subprocess.CREATE_NEW_CONSOLE)
        try:
            def dashboard_info():
                return json.loads(get("/v1/info"))

            def history_created():
                return (home / "Kalmetra" / "recordings" / "kalmetra.db").exists()

            def browser_opened():
                return (home / "opened.txt").exists()

            info = wait_for(dashboard_info)
            assert info["version"] == version("kalmetra"), info
            assert b'<div id="root">' in get("/"), "the dashboard page is missing"
            assert "pt-BR" in json.loads(get("/v1/locales"))["languages"], "the language files are missing"
            wait_for(history_created)
            wait_for(browser_opened)

            closed = subprocess.run([sys.executable, "-c", CLOSE_WINDOW, str(running.pid)], capture_output=True,
                                    text=True)
            assert closed.returncode == 0, closed.stderr
            running.wait(timeout=15)

            def dashboard_stopped():
                try:
                    get("/v1/info")
                except OSError:
                    return True
                return False

            wait_for(dashboard_stopped, seconds=15)
        finally:
            if running.poll() is None:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(running.pid)], capture_output=True)
            time.sleep(1)  # lets the stopped processes release the folder before it is removed
        print(f"Kalmetra {info['version']}: recorder, history and dashboard opened and closed with the window, "
              f"from {program}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
