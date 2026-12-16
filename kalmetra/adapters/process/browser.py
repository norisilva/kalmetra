import json
import threading
import time
import urllib.request
import webbrowser
from collections.abc import Callable

# Long enough for a first start at idle priority, while an antivirus scans the program's files.
DEFAULT_TIMEOUT = 60.0
_ANSWER_WITHIN = 5.0  # the API answers at idle priority, so late while something else keeps the computer busy
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def open_when_listening(port: int, url: str, open_page: Callable[[str], object] = webbrowser.open,
                        timeout: float = DEFAULT_TIMEOUT, interval: float = 0.25) -> bool:
    deadline = time.monotonic() + timeout
    while not _is_kalmetra(port, min(_ANSWER_WITHIN, max(deadline - time.monotonic(), interval))):
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval)
    try:
        return bool(open_page(url))
    except Exception:  # any browser setup can fail; the caller then shows the address to open by hand
        return False


def open_in_background(port: int, url: str, on_failure: Callable[[str], None],
                       timeout: float = DEFAULT_TIMEOUT) -> None:
    """Opens the page once the dashboard answers on the port, without holding up the caller."""

    def run() -> None:
        if not open_when_listening(port, url, timeout=timeout):
            on_failure(url)

    threading.Thread(target=run, name="kalmetra-browser", daemon=True).start()


def _is_kalmetra(port: int, timeout: float) -> bool:
    # Another program on the port must not get its page opened as the dashboard.
    try:
        with _NO_PROXY.open(f"http://127.0.0.1:{port}/v1/info", timeout=timeout) as response:
            return json.load(response).get("name") == "kalmetra"
    except (OSError, ValueError, AttributeError):
        return False
