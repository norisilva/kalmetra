# MIT License
#
# Copyright (c) [2025] [Ashwin Natarajan]
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# -------------------------------------- IMPORTS -----------------------------------------------------------------------

import asyncio
import socket
from typing import Awaitable, Callable, Dict, Optional

from .base_receiver import TelemetryTransport

_BACKOFF_START = 0.001  # seconds, first retry after a repeated error
_BACKOFF_MAX = 0.05  # seconds, cap while errors persist

# -------------------------------------- CLASSES -----------------------------------------------------------------------

class UdpTransport(TelemetryTransport):
    """An async-friendly UDP socket transport.

    Attributes:
        m_buffer_size (int): The buffer size used for receiving data.
        m_port (int): The UDP port this client is bound to.
        m_bind_ip (str): The IP address this client is bound to.
        m_socket (socket.socket): The underlying UDP socket object.
    """

    def __init__(self, port: int, bind_ip: str, buffer_size: int = 16384) -> None:
        """
        Initialize the UDP transport.

        Args:
            port (int): Port number to bind to.
            bind_ip (str): IP address to bind to (e.g., '127.0.0.1').
            buffer_size (int, optional): Size of the receive buffer. Defaults to 16384 bytes.
        """
        self.m_buffer_size = buffer_size
        self.m_port = port
        self.m_bind_ip = bind_ip
        self.m_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Exclusive where the OS has it (Windows), so a port another program holds fails the bind instead of
        # binding and receiving nothing, and nobody shares the port after us. INGEST DEF-07.
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusive is not None:
            self.m_socket.setsockopt(socket.SOL_SOCKET, exclusive, 1)
        self.m_socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.m_socket.setblocking(False)
        self.m_socket.bind((self.m_bind_ip, self.m_port))
        self.m_dropped: Dict[str, int] = {}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._callback: Optional[Callable[[bytes], Awaitable[None]]] = None

    def on_packet(self, callback: Callable[[bytes], Awaitable[None]]) -> Callable[[bytes], Awaitable[None]]:
        """Decorator to register the packet callback."""
        self._callback = callback
        return callback

    async def run(self) -> None:
        """Run until cancelled, delivering packets to the registered callback."""
        if self._callback is None:
            raise RuntimeError(
                "UdpTransport.run() called before a packet callback was registered. "
                "Use `on_packet` to register an async callback before calling `run`."
            )
        if self._loop is None:
            self._loop = asyncio.get_running_loop()
        backoff = 0.0
        while True:
            try:
                message, _ = await self._loop.sock_recvfrom(self.m_socket, self.m_buffer_size)
            except OSError as e:
                if self.m_socket.fileno() == -1:
                    return  # socket closed by close(), not a per-datagram error, not counted
                # Per-datagram failure (e.g. WinError 10040 oversized, 10054 reset). Count and keep receiving.
                code = getattr(e, "winerror", None) or e.errno
                reason = f"OSError/{code}"
                self.m_dropped[reason] = self.m_dropped.get(reason, 0) + 1
                # Yield to the event loop; back off while errors come back to back (e.g. 10050 network down)
                await asyncio.sleep(backoff)
                backoff = _BACKOFF_START if backoff == 0.0 else min(backoff * 2, _BACKOFF_MAX)
                continue
            backoff = 0.0
            await self._callback(message)

    async def close(self) -> None:
        """Close the UDP socket."""
        self.m_socket.close()

    def get_stats(self) -> dict:
        return {"dropped": dict(self.m_dropped)}
