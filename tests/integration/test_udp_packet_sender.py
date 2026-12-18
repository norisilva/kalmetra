import contextlib
import socket

import pytest

from kalmetra.adapters.outbound.udp.packet_sender import UdpPacketSender, UnknownTarget


@contextlib.contextmanager
def consumer():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.settimeout(2.0)
        yield receiver


def test_every_target_gets_every_packet_unchanged_in_order_from_one_socket():
    packets = [bytes([i]) * (29 + 60 * i) for i in range(20)]
    with consumer() as first, consumer() as second:
        with UdpPacketSender([first.getsockname(), second.getsockname()]) as sender:
            for packet in packets:
                sender.send(packet)

        from_first = [first.recvfrom(4096) for _ in packets]
        from_second = [second.recvfrom(4096) for _ in packets]

    assert [packet for packet, _ in from_first] == [packet for packet, _ in from_second] == packets
    assert len({origin for _, origin in from_first + from_second}) == 1
    assert sender.sent == 20 and sender.failures == {}


def test_a_closed_target_costs_the_others_nothing():
    with consumer() as closed:
        gone = closed.getsockname()
    with consumer() as listening, UdpPacketSender([gone, listening.getsockname()]) as sender:
        for i in range(50):
            sender.send(bytes([i]))

        assert [listening.recv(64) for _ in range(50)] == [bytes([i]) for i in range(50)]


def test_a_target_that_refuses_is_counted_and_the_others_go_on():
    too_big = b"x" * 70_000
    with consumer() as listening, UdpPacketSender([listening.getsockname()]) as sender:
        sender.send(too_big)
        sender.send(b"fits")

        assert listening.recv(64) == b"fits"
        target = "127.0.0.1:%d" % listening.getsockname()[1]
        assert sender.failures == {target: 1}
        assert sender.last_errors[target]
        assert sender.sent == 1


def test_a_host_that_does_not_exist_is_refused_before_sending(monkeypatch):
    def not_found(*args):
        raise socket.gaierror("not found")

    monkeypatch.setattr(socket, "getaddrinfo", not_found)  # some networks answer for any name
    with pytest.raises(UnknownTarget) as refused:
        UdpPacketSender([("overlay", 20777)])

    assert refused.value.host == "overlay"


def test_a_name_no_computer_can_have_is_refused():
    with pytest.raises(UnknownTarget):
        UdpPacketSender([("a..b", 20777)])


def test_targets_outside_this_computer_are_told_apart():
    with UdpPacketSender([("127.0.0.1", 1), ("localhost", 2), ("192.0.2.7", 3)]) as sender:
        assert sender.outside_targets == ["192.0.2.7:3"]
