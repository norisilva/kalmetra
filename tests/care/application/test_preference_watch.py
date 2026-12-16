import threading
import time

from kalmetra.care.application.preference_watch import PreferenceWatch
from kalmetra.care.domain.preferences import CarePreferences


class Store:
    def __init__(self) -> None:
        self.saved = CarePreferences()
        self.reads = 0
        self.fails = False

    def load(self) -> CarePreferences:
        self.reads += 1
        if self.fails:
            raise RuntimeError("store bug")
        return self.saved


def wait_until(condition) -> None:
    deadline = time.monotonic() + 3
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.002)


def test_a_change_is_handed_over_once():
    store = Store()
    watch = PreferenceWatch(store, CarePreferences(), every=0.005)
    watch.start()
    wait_until(lambda: store.reads > 2)
    assert watch.take_change() is None
    store.saved = CarePreferences(volume=20)
    wait_until(lambda: watch.take_change() == CarePreferences(volume=20))
    assert watch.take_change() is None
    watch.close()


def test_a_store_that_fails_keeps_what_was_known_and_is_tried_again():
    store = Store()
    store.fails = True
    watch = PreferenceWatch(store, CarePreferences(), every=0.005)
    watch.start()
    wait_until(lambda: store.reads > 2)
    assert watch.take_change() is None
    store.saved, store.fails = CarePreferences(sound=False), False
    wait_until(lambda: watch.take_change() == CarePreferences(sound=False))
    watch.close()


def test_a_file_that_is_gone_never_brings_the_defaults_back():
    store = Store()
    known = CarePreferences(volume=10, muted=frozenset({"blue_flag"}))
    store.saved = None
    watch = PreferenceWatch(store, known, every=0.005)
    watch.start()
    wait_until(lambda: store.reads > 2)
    assert watch.take_change() is None
    watch.close()


def test_closing_never_waits_for_the_next_look():
    watch = PreferenceWatch(Store(), CarePreferences(), every=60.0)
    watch.start()
    started = time.monotonic()
    watch.close()
    assert time.monotonic() - started < 1.0
    assert "kalmetra-care-preferences" not in [thread.name for thread in threading.enumerate()]


def test_no_change_is_lost_between_two_threads():
    store = Store()
    watch = PreferenceWatch(store, CarePreferences(), every=0.0001)
    watch.start()
    seen = None
    for volume in [*range(1, 100)] * 5:
        store.saved = CarePreferences(volume=volume)
        seen = watch.take_change() or seen
    deadline = time.monotonic() + 3
    while seen != store.saved and time.monotonic() < deadline:
        seen = watch.take_change() or seen
    watch.close()
    assert seen == store.saved
