import sys
import threading

CTRL_C_EVENT = 0
CTRL_BREAK_EVENT = 1
CTRL_CLOSE_EVENT = 2
_STOP_EVENTS = frozenset({CTRL_BREAK_EVENT, CTRL_CLOSE_EVENT, 5, 6})  # 5 and 6: log off, shut down
_WINDOWS_GRACE_SECONDS = 4.5  # Windows ends the process about 5 s after the window is closed
_handlers: list[object] = []  # keeps the callbacks alive for as long as Windows may call them


def handle_console_event(event: int, stop: threading.Event, finished: threading.Event, grace: float) -> bool:
    if event not in _STOP_EVENTS:
        return False  # Ctrl+C keeps Python's own handling, which already stops the recording
    stop.set()
    finished.wait(grace)
    return True


def stop_when_closed(stop: threading.Event, finished: threading.Event) -> None:
    """Closing the window or Ctrl+Break stops like Ctrl+C, so the open session is saved, not left to recovery."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    handler_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
    handler = handler_type(lambda event: handle_console_event(event, stop, finished, _WINDOWS_GRACE_SECONDS))
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.SetConsoleCtrlHandler.argtypes = (handler_type, wintypes.BOOL)
    if kernel32.SetConsoleCtrlHandler(handler, True):
        _handlers.append(handler)
