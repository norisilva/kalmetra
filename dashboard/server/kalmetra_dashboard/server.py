import http.client
import json
import socket
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

LOOPBACK = "127.0.0.1"
LOCAL_HOST_NAMES = frozenset({"127.0.0.1", "localhost"})
SITE = Path(__file__).with_name("site")
DATA_PREFIX = "/v1"
API_DESCRIPTION = "/openapi.json"
# Everything the page needs comes from here; uPlot styles its elements inline.
CONTENT_POLICY = (
    "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none';"
    " base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# Windows reads file types from the registry, where an editor can leave .js as text/plain.
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".json": "application/json",
         ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2"}
FORWARDED = ("Content-Type", "X-Kalmetra-Request", "Accept", "Accept-Language", "Origin")
MOST_BODY_BYTES = 1 << 20  # what the API takes is a few lines of settings
LONGEST_GOODBYE = 1.0  # seconds
NOT_FORWARDED_BACK = frozenset({"transfer-encoding", "connection", "content-length", "keep-alive", "server", "date"})


def built_site() -> Path | None:
    """Built from dashboard/ with Node and shipped ready; a checkout without the build serves only the data."""
    return SITE if (SITE / "index.html").is_file() else None


class DashboardServer(ThreadingHTTPServer):
    """The pages of the dashboard, and the requests for data passed on to the Kalmetra API."""

    daemon_threads = True  # a page that follows a stream never ends its request: closing must not wait for it
    allow_reuse_address = False  # on Windows it would let another program take the port too

    def __init__(self, port: int, api_port: int, site: Path | None = None) -> None:
        self.api_port = api_port
        self.site = site
        super().__init__((LOOPBACK, port), _Handler)

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request: object, client_address: object) -> None:
        if not isinstance(sys.exception(), ConnectionError):  # a page closed before its answer is no error
            super().handle_error(request, client_address)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # each answer ends with the connection, so a stream needs no framing
    timeout = 10  # a request that stops coming must not hold a thread for ever
    server: DashboardServer

    def do_GET(self) -> None:
        self._answer()

    def do_HEAD(self) -> None:
        self._answer()

    def do_PUT(self) -> None:
        self._answer()

    def do_POST(self) -> None:
        self._answer()

    def do_DELETE(self) -> None:
        self._answer()

    def do_PATCH(self) -> None:
        self._answer()

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _answer(self) -> None:
        if not self._asked_by_a_local_name():
            return self._problem(403, "invalid-host-or-origin")
        path = urlsplit(self.path).path
        if path in (DATA_PREFIX, API_DESCRIPTION) or path.startswith(DATA_PREFIX + "/"):
            return self._pass_to_api()  # the Origin goes along: the API knows which pages the user allowed
        if not self._from_a_local_page():
            return self._problem(403, "invalid-host-or-origin")
        if self.command not in ("GET", "HEAD"):
            return self._problem(405, "method-not-allowed")
        self._serve_page(unquote(path))

    def _asked_by_a_local_name(self) -> bool:
        # A web page can point its own host name at 127.0.0.1 to read local services through the browser.
        host = urlsplit("//" + (self.headers.get("Host") or LOOPBACK)).hostname
        return host in LOCAL_HOST_NAMES

    def _from_a_local_page(self) -> bool:
        origin = self.headers.get("Origin")
        return origin is None or _host_of(origin) in LOCAL_HOST_NAMES

    def _serve_page(self, path: str) -> None:
        site = self.server.site
        file = None if site is None else (site / path.lstrip("/\\")).resolve() if path != "/" else site / "index.html"
        if site is None or file is None or not file.resolve().is_relative_to(site.resolve()):
            return self._problem(404 if site is None else 403, "not-found")
        if not file.is_file():
            return self._problem(404, "not-found")
        content = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", TYPES.get(file.suffix.lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Security-Policy", CONTENT_POLICY)
        self.send_header("X-Content-Type-Options", "nosniff")
        if file.name == "index.html":
            self.send_header("Cache-Control", "no-cache")  # its asset names change with every build
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def _pass_to_api(self) -> None:
        if self.headers.get("Transfer-Encoding"):
            return self._problem(411, "length-required")
        length = _length_of(self.headers.get("Content-Length"))
        if length is None:
            return self._problem(400, "invalid-length")
        if length > MOST_BODY_BYTES:
            return self._problem(413, "too-large")
        try:
            body = self.rfile.read(length) if length else None
        except TimeoutError:
            return self._problem(408, "request-timeout")
        headers = {name: value for name in FORWARDED if (value := self.headers.get(name)) is not None}
        connection = http.client.HTTPConnection(LOOPBACK, self.server.api_port, timeout=30)
        answering = False
        try:
            connection.request(self.command, self.path, body, headers)
            response = connection.getresponse()
            self.send_response(response.status)
            for name, value in response.getheaders():
                if name.lower() not in NOT_FORWARDED_BACK:
                    self.send_header(name, value)
            self.end_headers()
            answering = True
            while chunk := response.read1(65536):
                self.wfile.write(chunk)
                self.wfile.flush()
        except (OSError, http.client.HTTPException):
            if not answering:  # once it answers, all that is left is to end the connection
                self._problem(502, "api-unavailable")
        finally:
            connection.close()

    def _problem(self, status: int, code: str) -> None:
        body = json.dumps({"error": {"code": code}}).encode()  # no text: the page says it in the user's language
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self._take_the_rest()

    def _take_the_rest(self) -> None:
        # Windows throws an answer away when the connection closes with part of the request still unread.
        until = time.monotonic() + LONGEST_GOODBYE
        try:
            self.connection.shutdown(socket.SHUT_WR)
            while (left := until - time.monotonic()) > 0:
                self.connection.settimeout(left)
                if not self.connection.recv(65536):
                    return
        except OSError:  # gone, or silent for too long
            pass


def _length_of(text: str | None) -> int | None:
    if text is None:
        return 0
    return int(text) if text.isascii() and text.isdigit() and len(text) < 12 else None


def _host_of(origin: str) -> str | None:
    try:
        return urlsplit(origin).hostname
    except ValueError:
        return None
