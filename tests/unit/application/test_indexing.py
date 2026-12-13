from kalmetra.application.indexing import index_recording, index_recordings
from kalmetra.domain.history import IndexedSession, SessionSummary
from tests.fakes import FakeGame, fake_packet


class FakeSource:
    def __init__(self, recordings: dict[str, list[tuple[float, bytes]]], stamp: str = "v1", part: int = 1) -> None:
        self.recordings = recordings
        self.stamp_value = stamp
        self.part_value = part
        self.reads = 0

    def part(self, location: str) -> int:
        return self.part_value

    def stamp(self, location: str) -> str:
        return self.stamp_value

    def packets(self, location: str):
        self.reads += 1
        return iter(self.recordings[location])


class FakeStore:
    def __init__(self) -> None:
        self.saved: dict[str, tuple[str, list[IndexedSession]]] = {}

    def is_indexed(self, location: str, stamp: str) -> bool:
        return location in self.saved and self.saved[location][0] == stamp

    def replace(self, location: str, stamp: str, sessions) -> None:
        self.saved[location] = (stamp, list(sessions))


def test_every_session_in_a_recording_is_summarized_on_its_own():
    packets = [(10.0, fake_packet(7)), (10.5, fake_packet(0)), (11.0, fake_packet(8)), (12.0, fake_packet(7, True))]
    store = FakeStore()

    sessions = index_recording("race.f1pcap", FakeGame(), FakeSource({"race.f1pcap": packets}), store)

    assert [(s.session_label, s.started_at, s.ended_at, s.packet_count) for s in sessions] == [
        ("s7", 10.0, 12.0, 2), ("s8", 11.0, 11.0, 1)
    ]
    assert [s.summary.finished for s in sessions] == [True, False]
    assert [dict(s.summary.extras)["packets"] for s in sessions] == ["2", "1"]
    assert [dict(s.details.extras)["packets"] for s in sessions] == ["2", "1"]
    assert store.saved["race.f1pcap"][1] == sessions


def test_an_unchanged_recording_is_not_read_again():
    source, store = FakeSource({"race.f1pcap": [(10.0, fake_packet(7))]}), FakeStore()
    index_recording("race.f1pcap", FakeGame(), source, store)

    assert index_recording("race.f1pcap", FakeGame(), source, store) is None
    assert source.reads == 1


def test_a_changed_recording_is_indexed_again():
    source, store = FakeSource({"race.f1pcap": [(10.0, fake_packet(7))]}), FakeStore()
    index_recording("race.f1pcap", FakeGame(), source, store)
    source.stamp_value = "v2"

    assert index_recording("race.f1pcap", FakeGame(), source, store) is not None
    assert store.saved["race.f1pcap"][0] == "v2"


def test_a_failing_classifier_leaves_the_session_unclassified():
    store = FakeStore()

    sessions = index_recording("race.f1pcap", FakeGame(classifier_observe_fails=True),
                               FakeSource({"race.f1pcap": [(10.0, fake_packet(7))]}), store)

    assert [(s.packet_count, s.details) for s in sessions] == [(1, None)]


def test_a_failing_summarizer_leaves_the_session_with_an_empty_summary():
    sessions = index_recording("race.f1pcap", FakeGame(summarizer_fails=True),
                               FakeSource({"race.f1pcap": [(10.0, fake_packet(7)), (11.0, fake_packet(7))]}),
                               FakeStore())

    assert [(s.packet_count, s.summary) for s in sessions] == [(2, SessionSummary())]


def test_sessions_carry_the_part_of_the_recording():
    sessions = index_recording("race_part2.f1pcap", FakeGame(),
                               FakeSource({"race_part2.f1pcap": [(10.0, fake_packet(7))]}, part=2), FakeStore())

    assert [s.part for s in sessions] == [2]


class FakeReporter:
    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def indexed(self, location: str) -> None:
        self.events.append(("indexed", location))

    def index_failed(self, location: str, error: Exception) -> None:
        self.events.append(("failed", location))


def test_many_recordings_are_indexed_and_each_outcome_reported():
    source = FakeSource({"race.f1pcap": [(10.0, fake_packet(7))], "known.f1pcap": [(10.0, fake_packet(8))]})
    store, reporter = FakeStore(), FakeReporter()
    index_recording("known.f1pcap", FakeGame(), source, store)
    games = {"race.f1pcap": FakeGame(), "known.f1pcap": FakeGame(), "broken.f1pcap": FakeGame()}

    succeeded = index_recordings(["race.f1pcap", "other-game.f1pcap", "known.f1pcap", "broken.f1pcap"],
                                 games.get, source, store, reporter)

    assert not succeeded
    assert reporter.events == [("indexed", "race.f1pcap"), ("failed", "broken.f1pcap")]
    assert set(store.saved) == {"race.f1pcap", "known.f1pcap"}


def test_indexing_nothing_succeeds():
    assert index_recordings([], lambda location: None, FakeSource({}), FakeStore(), FakeReporter())
