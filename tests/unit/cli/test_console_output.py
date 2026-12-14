import os
import subprocess
import sys
import threading
import time

from kalmetra.adapters.inbound.cli.console_output import BackgroundPrinter


def test_lines_are_printed_in_order_and_flushed_on_request():
    printed: list[str] = []
    printer = BackgroundPrinter(printed.append)

    for line in ("one", "two", "three"):
        printer(line)
    printer.flush(timeout=2.0)

    assert printed == ["one", "two", "three"]


def test_a_line_that_cannot_be_written_does_not_stop_the_next_ones():
    printed: list[str] = []

    def write(line):
        if line == "bad":
            raise UnicodeEncodeError("cp1252", line, 0, 1, "cannot encode")
        printed.append(line)

    printer = BackgroundPrinter(write)
    printer("bad")
    printer("good")

    assert printer.flush(timeout=2.0)
    assert printed == ["good"]


def test_a_paused_console_never_holds_up_the_caller():
    # A mouse selection in a Windows console pauses every write until it ends.
    paused = threading.Event()
    printer = BackgroundPrinter(lambda line: paused.wait(), capacity=10)

    started = time.monotonic()
    for number in range(1000):
        printer(str(number))
    elapsed = time.monotonic() - started

    assert elapsed < 0.5
    assert not printer.flush(timeout=0.1)
    paused.set()


def test_messages_sent_to_a_file_or_another_program_are_utf8():
    environment = {name: value for name, value in os.environ.items() if name not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    finished = subprocess.run([sys.executable, "-m", "kalmetra", "--lang", "pt-BR", "--help"], capture_output=True,
                              env=environment, timeout=60)

    assert "opções" in finished.stdout.decode("utf-8")
