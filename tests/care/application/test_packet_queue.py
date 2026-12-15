import threading
import time

from kalmetra.care.application.packet_queue import PacketQueue


def test_packets_come_out_in_the_order_they_went_in():
    queue = PacketQueue(capacity=8)
    for number in range(3):
        queue.offer(float(number), bytes([number]))

    assert [queue.next_packet(0.01) for _ in range(3)] == [(0.0, b"\x00"), (1.0, b"\x01"), (2.0, b"\x02")]


def test_a_full_queue_drops_the_oldest_and_counts_because_an_old_packet_is_no_use_to_an_alert():
    queue = PacketQueue(capacity=2)
    for number in range(5):
        queue.offer(float(number), bytes([number]))

    assert [queue.next_packet(0.01)[1] for _ in range(2)] == [b"\x03", b"\x04"]
    assert queue.dropped == 3


def test_an_empty_queue_gives_none_after_the_timeout():
    start = time.monotonic()

    assert PacketQueue(capacity=2).next_packet(0.05) is None
    assert time.monotonic() - start >= 0.04


def test_a_waiting_reader_wakes_as_soon_as_a_packet_is_offered():
    queue = PacketQueue(capacity=2)
    woke_after = []

    def read() -> None:
        start = time.perf_counter()
        queue.next_packet(2.0)
        woke_after.append(time.perf_counter() - start)

    reader = threading.Thread(target=read)
    reader.start()
    time.sleep(0.05)
    queue.offer(1.0, b"x")
    reader.join(3.0)

    assert 0.04 < woke_after[0] < 0.5
