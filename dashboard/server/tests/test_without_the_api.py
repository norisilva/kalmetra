import subprocess
import sys


def test_the_dashboard_program_loads_nothing_of_the_backend():
    code = ("import sys, kalmetra_dashboard.server; print(sorted(name for name in sys.modules"
            " if name.startswith('kalmetra') and not name.startswith('kalmetra_dashboard')))")
    finished = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert finished.stdout.strip() == "[]"


def test_a_port_in_use_ends_the_program_with_one_line_and_no_traceback():
    import socket

    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        done = subprocess.run([sys.executable, "-m", "kalmetra_dashboard", "--port", str(taken.getsockname()[1])],
                              capture_output=True, text=True, timeout=30)
    assert done.returncode == 1 and "Traceback" not in done.stderr and done.stderr.count("\n") == 1
