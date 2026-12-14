import threading
import time

from kalmetra.adapters.inbound.cli.console_window import (
    CTRL_BREAK_EVENT,
    CTRL_C_EVENT,
    CTRL_CLOSE_EVENT,
    handle_console_event,
)


def test_closing_the_window_asks_for_a_stop_and_waits_for_it():
    stop, finished = threading.Event(), threading.Event()
    finished.set()

    assert handle_console_event(CTRL_CLOSE_EVENT, stop, finished, grace=1.0)
    assert stop.is_set()


def test_the_wait_for_a_stop_is_bounded_by_the_time_windows_gives():
    stop, finished = threading.Event(), threading.Event()
    started = time.monotonic()

    assert handle_console_event(CTRL_CLOSE_EVENT, stop, finished, grace=0.05)
    assert time.monotonic() - started < 0.5


def test_ctrl_break_stops_like_closing_the_window_instead_of_killing_the_recording():
    stop, finished = threading.Event(), threading.Event()
    finished.set()

    assert handle_console_event(CTRL_BREAK_EVENT, stop, finished, grace=1.0)
    assert stop.is_set()


def test_ctrl_c_is_left_to_python():
    stop, finished = threading.Event(), threading.Event()

    assert not handle_console_event(CTRL_C_EVENT, stop, finished, grace=1.0)
    assert not stop.is_set()
