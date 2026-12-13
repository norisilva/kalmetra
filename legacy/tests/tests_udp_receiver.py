"""UdpTransport survives per-datagram OSError (INGEST DEF-05). Simulated socket, no OS dependency."""

import asyncio
from unittest.mock import MagicMock

import pytest

from lib.socket_receiver import udp_receiver
from lib.socket_receiver.udp_receiver import UdpTransport


class _FakeLoop:
    """Replays a scripted list of results for sock_recvfrom; exhaustion ends the run by cancellation."""

    def __init__(self, script):
        self._script = list(script)

    async def sock_recvfrom(self, _sock, _size):
        if not self._script:
            raise asyncio.CancelledError()
        item = self._script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item, ("127.0.0.1", 1234)


@pytest.fixture
def transport(monkeypatch):
    fake_socket = MagicMock()
    fake_socket.fileno.return_value = 7
    fake_module = MagicMock()
    fake_module.socket.return_value = fake_socket
    monkeypatch.setattr(udp_receiver, "socket", fake_module)  # module-local only, loop internals untouched
    return UdpTransport(20777, "127.0.0.1", buffer_size=4096)


def _oserror(winerror):
    err = OSError(winerror, "simulated")
    err.winerror = winerror
    return err


async def _run(transport, script):
    received = []

    @transport.on_packet
    async def _cb(data: bytes) -> None:
        received.append(data)

    transport._loop = _FakeLoop(script)  # pylint: disable=protected-access
    with pytest.raises(asyncio.CancelledError):
        await transport.run()
    return received


@pytest.mark.parametrize("winerror", [10040, 10054])
async def test_oserror_is_counted_and_next_datagram_is_processed(transport, winerror):
    received = await _run(transport, [b"one", _oserror(winerror), b"two"])
    assert received == [b"one", b"two"]
    assert transport.get_stats()["dropped"] == {f"OSError/{winerror}": 1}


async def test_repeated_errors_keep_receiver_alive_and_accumulate(transport):
    received = await _run(transport, [_oserror(10040), _oserror(10040), _oserror(10054), b"ok"])
    assert received == [b"ok"]
    assert transport.get_stats()["dropped"] == {"OSError/10040": 2, "OSError/10054": 1}


async def test_oserror_after_close_ends_run_without_spinning(transport):
    transport.m_socket.fileno.return_value = -1
    received = await _run_closed(transport)
    assert received == []
    assert transport.get_stats()["dropped"] == {}  # orderly shutdown leaves no false entry


async def test_persistent_errors_yield_to_other_tasks(transport):
    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0)
            ticks += 1

    class _AlwaysFailing:
        raised = 0

        async def sock_recvfrom(self, _sock, _size):
            _AlwaysFailing.raised += 1
            if ticks >= 3 or _AlwaysFailing.raised > 100000:
                raise asyncio.CancelledError()
            raise _oserror(10050)

    @transport.on_packet
    async def _cb(_data: bytes) -> None:
        pass

    transport._loop = _AlwaysFailing()  # pylint: disable=protected-access
    task = asyncio.create_task(ticker())
    try:
        with pytest.raises(asyncio.CancelledError):
            await transport.run()
    finally:
        task.cancel()
    assert ticks >= 3
    assert _AlwaysFailing.raised < 1000  # backs off instead of spinning


async def test_backoff_grows_on_consecutive_errors_and_resets_on_good_datagram(transport, monkeypatch):
    delays = []

    async def fake_sleep(delay):
        delays.append(delay)

    fake_asyncio = MagicMock(wraps=asyncio)
    fake_asyncio.sleep = fake_sleep
    monkeypatch.setattr(udp_receiver, "asyncio", fake_asyncio)
    err = lambda: _oserror(10050)  # noqa: E731
    received = await _run(transport, [err(), err(), err(), b"ok", err()])
    assert received == [b"ok"]
    assert delays[0] == 0.0
    assert 0 < delays[1] < delays[2]
    assert delays[3] == 0.0  # reset after the good datagram


async def _run_closed(transport):
    received = []

    @transport.on_packet
    async def _cb(data: bytes) -> None:
        received.append(data)

    transport._loop = _FakeLoop([OSError(9, "closed")])  # pylint: disable=protected-access
    await transport.run()
    return received
