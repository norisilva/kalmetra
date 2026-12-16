import os
import subprocess
import sys


def low_priority_launch(arguments: list[str]) -> tuple[list[str], int]:
    creation_flags = subprocess.IDLE_PRIORITY_CLASS if sys.platform == "win32" else 0
    program = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "kalmetra"]
    return [*program, *arguments], creation_flags


def start_low_priority(arguments: list[str], environment: dict[str, str] | None = None) -> subprocess.Popen:
    """Runs another Kalmetra command that only gets the CPU time the game leaves idle."""
    command, creation_flags = low_priority_launch(arguments)
    return subprocess.Popen(command, creationflags=creation_flags, env=environment)


def start_normal_priority(arguments: list[str], environment: dict[str, str] | None = None) -> subprocess.Popen:
    """Runs another Kalmetra command at the normal priority: for what has to answer while the game runs."""
    command, _ = low_priority_launch(arguments)
    return subprocess.Popen(command, env=environment)


def lower_own_priority() -> None:
    if sys.platform == "win32":
        _enter_windows_class(subprocess.IDLE_PRIORITY_CLASS)
    else:
        os.nice(19)


def restore_own_priority() -> None:
    if sys.platform == "win32":  # elsewhere only an administrator can raise it again
        _enter_windows_class(subprocess.NORMAL_PRIORITY_CLASS)


def _enter_windows_class(priority_class: int) -> None:
    # Not PROCESS_MODE_BACKGROUND_BEGIN: it trims the working set and made recovery 24x slower (measured).
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    kernel32.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    if not kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), priority_class):
        raise ctypes.WinError(ctypes.get_last_error())
