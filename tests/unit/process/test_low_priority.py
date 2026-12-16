import subprocess
import sys

import pytest

from kalmetra.adapters.process import low_priority
from kalmetra.adapters.process.low_priority import low_priority_launch


def test_command_runs_kalmetra_with_the_same_python():
    command, _ = low_priority_launch(["recover", "a.f1pcap.part"])

    assert command == [sys.executable, "-m", "kalmetra", "recover", "a.f1pcap.part"]


def test_the_packaged_program_runs_itself(monkeypatch):
    monkeypatch.setattr(low_priority.sys, "frozen", True, raising=False)

    command, _ = low_priority_launch(["index"])

    assert command == [sys.executable, "index"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows priority classes")
def test_windows_process_starts_in_the_idle_priority_class():
    _, creation_flags = low_priority_launch([])

    assert creation_flags == subprocess.IDLE_PRIORITY_CLASS


def test_posix_process_lowers_its_own_niceness(monkeypatch):
    calls: list[int] = []
    monkeypatch.setattr(low_priority.sys, "platform", "linux")
    monkeypatch.setattr(low_priority.os, "nice", calls.append, raising=False)

    low_priority.lower_own_priority()

    assert calls == [19]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows priority classes")
@pytest.mark.parametrize(("change", "priority"), [
    ("lower_own_priority()", "IDLE_PRIORITY_CLASS"),
    ("lower_own_priority(); restore_own_priority()", "NORMAL_PRIORITY_CLASS"),
])
def test_windows_process_changes_its_own_priority_class(change, priority):
    # In a child process, so the test run itself keeps its priority.
    code = (
        f"import ctypes; from kalmetra.adapters.process.low_priority import *; {change}; "
        "k = ctypes.WinDLL('kernel32'); k.GetCurrentProcess.restype = ctypes.c_void_p; "
        "k.GetPriorityClass.argtypes = (ctypes.c_void_p,); print(k.GetPriorityClass(k.GetCurrentProcess()))"
    )

    finished = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)

    assert int(finished.stdout) == getattr(subprocess, priority)


def test_a_helper_can_be_given_its_own_environment(monkeypatch):
    started: dict = {}
    monkeypatch.setattr(low_priority.subprocess, "Popen", lambda command, **options: started.update(options))

    low_priority.start_low_priority(["index"], environment={"A": "1"})

    assert started["env"] == {"A": "1"}
