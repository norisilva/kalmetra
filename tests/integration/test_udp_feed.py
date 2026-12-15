import socket
import time

import pytest

from kalmetra.adapters.inbound.udp.packet_feed import UdpPacketFeed
from kalmetra.application.ports import FeedClosed


def send(port: int, payloads: list[bytes]) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        for payload in payloads:
            sender.sendto(payload, ("127.0.0.1", port))


def collect(feed: UdpPacketFeed, count: int, timeout: float = 2.0) -> list[tuple[float, bytes]]:
    items, deadline = [], time.monotonic() + timeout
    while len(items) < count and time.monotonic() < deadline:
        item = feed.next_packet(0.1)
        if item is not None:
            items.append(item)
    return items


@pytest.fixture
def feed():
    udp_feed = UdpPacketFeed(port=0, bind_address="127.0.0.1")
    udp_feed.start()
    yield udp_feed
    udp_feed.close()


def test_datagrams_arrive_in_order_with_receive_time(feed):
    payloads = [bytes([i]) * 100 for i in range(50)]
    before = time.time()

    send(feed.port, payloads)
    items = collect(feed, 50)

    assert [packet for _, packet in items] == payloads
    assert all(before <= received_at <= time.time() for received_at, _ in items)
    assert feed.received == 50


def test_largest_game_packet_arrives_whole(feed):
    send(feed.port, [b"z" * 1470])

    assert collect(feed, 1)[0][1] == b"z" * 1470


def test_no_packet_returns_none_after_timeout(feed):
    assert feed.next_packet(0.05) is None


def test_full_queue_drops_and_counts_instead_of_blocking():
    small = UdpPacketFeed(port=0, bind_address="127.0.0.1", queue_capacity=3)
    small.start()
    try:
        send(small.port, [b"p"] * 10)
        deadline = time.monotonic() + 2.0
        while small.received < 10 and time.monotonic() < deadline:
            time.sleep(0.01)

        assert small.received == 10
        assert small.dropped == 7
    finally:
        small.close()


def test_closed_feed_hands_over_queued_packets_then_reports_closed():
    udp_feed = UdpPacketFeed(port=0, bind_address="127.0.0.1")
    udp_feed.start()
    send(udp_feed.port, [b"a", b"b"])
    deadline = time.monotonic() + 2.0
    while udp_feed.received < 2 and time.monotonic() < deadline:
        time.sleep(0.01)

    udp_feed.close()

    assert [udp_feed.next_packet(0.1)[1], udp_feed.next_packet(0.1)[1]] == [b"a", b"b"]
    with pytest.raises(FeedClosed):
        udp_feed.next_packet(0.1)


def test_port_held_by_another_program_fails_to_open():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as holder:
        holder.bind(("127.0.0.1", 0))
        with pytest.raises(OSError):
            UdpPacketFeed(port=holder.getsockname()[1], bind_address="127.0.0.1")


class FlakySocket:
    """Fails a few times, then delivers one packet, then times out until closed."""

    def __init__(self, failures: int) -> None:
        self._failures = failures
        self._delivered = False

    def recv(self, size: int) -> bytes:
        if self._failures:
            self._failures -= 1
            raise OSError(10050, "network is down")
        if not self._delivered:
            self._delivered = True
            return b"after-errors"
        raise TimeoutError

    def close(self) -> None:
        pass


def test_receive_errors_are_counted_and_receiving_goes_on():
    udp_feed = UdpPacketFeed(port=0, bind_address="127.0.0.1")
    udp_feed._socket.close()
    udp_feed._socket = FlakySocket(failures=5)
    udp_feed.start()
    try:
        item = udp_feed.next_packet(2.0)
    finally:
        udp_feed.close()

    assert item[1] == b"after-errors"
    assert udp_feed.receive_errors == 5


def test_every_packet_is_passed_on_to_the_other_program_as_received():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other_program:
        other_program.bind(("127.0.0.1", 0))
        other_program.settimeout(2.0)
        forwarding = UdpPacketFeed(port=0, bind_address="127.0.0.1", forward_port=other_program.getsockname()[1])
        forwarding.start()
        try:
            payloads = [bytes([i]) * 200 for i in range(20)]
            send(forwarding.port, payloads)

            assert [other_program.recv(2048) for _ in payloads] == payloads
            assert [packet for _, packet in collect(forwarding, 20)] == payloads
        finally:
            forwarding.close()


def test_a_closed_other_program_does_not_stop_the_recording():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as closed:
        closed.bind(("127.0.0.1", 0))
        gone = closed.getsockname()[1]
    forwarding = UdpPacketFeed(port=0, bind_address="127.0.0.1", forward_port=gone)
    forwarding.start()
    try:
        send(forwarding.port, [b"a", b"b", b"c"])

        assert [packet for _, packet in collect(forwarding, 3)] == [b"a", b"b", b"c"]
        assert forwarding.receive_errors == 0
    finally:
        forwarding.close()


def test_tap_sees_every_packet_in_order_with_the_receive_time_and_recording_still_gets_them():
    seen = []
    tapped = UdpPacketFeed(port=0, bind_address="127.0.0.1", tap=lambda at, packet: seen.append((at, packet)))
    tapped.start()
    try:
        payloads = [bytes([i]) * 20 for i in range(30)]
        send(tapped.port, payloads)

        recorded = collect(tapped, 30)

        assert [packet for _, packet in seen] == payloads
        assert seen == recorded
    finally:
        tapped.close()


def test_a_tap_that_fails_costs_the_recording_nothing_and_is_counted():
    def broken(at, packet):
        raise RuntimeError("care bug")

    tapped = UdpPacketFeed(port=0, bind_address="127.0.0.1", tap=broken)
    tapped.start()
    try:
        send(tapped.port, [b"a", b"b", b"c"])

        assert [packet for _, packet in collect(tapped, 3)] == [b"a", b"b", b"c"]
        assert tapped.tap_errors == 3
        assert tapped.receive_errors == 0
    finally:
        tapped.close()


def test_a_packet_is_queued_for_recording_before_the_tap_sees_it():
    queued_when_tapped = []
    tapped = UdpPacketFeed(port=0, bind_address="127.0.0.1",
                           tap=lambda at, packet: queued_when_tapped.append(tapped.next_packet(0)))
    tapped.start()
    try:
        send(tapped.port, [b"a"])
        deadline = time.monotonic() + 2.0
        while not queued_when_tapped and time.monotonic() < deadline:
            time.sleep(0.01)

        assert queued_when_tapped[0][1] == b"a"
    finally:
        tapped.close()
