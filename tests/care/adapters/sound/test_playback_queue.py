from kalmetra.care.adapters.sound.playback_queue import PlaybackQueue, SoundRequest
from tests.care.adapters.sound.fakes import an_alert


def a_request(name: str, priority: int = 2, deadline: float = 1.0) -> SoundRequest:
    return SoundRequest(b"", an_alert(name, priority, deadline=deadline))


def names(requests) -> list[str]:
    return [request.alert.text_key.removeprefix("care.alert.") for request in requests]


def drain(queue: PlaybackQueue) -> list[str]:
    return names(iter(queue.pop, None))


def test_the_most_urgent_comes_first_and_equals_in_order_of_arrival():
    queue = PlaybackQueue()
    for name, priority in (("rule", 5), ("first", 2), ("second", 2), ("start", 1)):
        assert queue.offer(a_request(name, priority)) is None
    assert drain(queue) == ["start", "first", "second", "rule"]


def test_a_full_queue_loses_the_least_urgent_and_says_which():
    queue = PlaybackQueue(capacity=2)
    queue.offer(a_request("rule", 5))
    queue.offer(a_request("flag", 2))
    assert names([queue.offer(a_request("start", 1))]) == ["rule"]
    assert drain(queue) == ["start", "flag"]


def test_a_full_queue_refuses_what_is_less_urgent_than_all_it_has():
    queue = PlaybackQueue(capacity=1)
    queue.offer(a_request("flag", 2))
    assert names([queue.offer(a_request("rule", 5))]) == ["rule"]
    assert drain(queue) == ["flag"]


def test_what_passed_its_deadline_comes_out_unplayed():
    queue = PlaybackQueue()
    queue.offer(a_request("short", 1, deadline=0.2))
    queue.offer(a_request("long", 2, deadline=1.0))
    assert names(queue.drop_expired(100.2)) == []
    assert names(queue.drop_expired(100.3)) == ["short"]
    assert drain(queue) == ["long"]
