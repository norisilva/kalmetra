import json
import socket
import struct
import sys
import threading
import time
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from kalmetra_dashboard.__main__ import main
from kalmetra_dashboard.server import DashboardServer


class FakeApi(BaseHTTPRequestHandler):
    """Writes back what it received, so a test sees what the dashboard passed on."""

    protocol_version = "HTTP/1.0"

    def do_GET(self):
        if self.path == "/v1/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for number in range(3):
                self.wfile.write(f"data: {number}\n\n".encode())
                self.wfile.flush()
            return
        if self.path == "/v1/missing":
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error": {"code": "not-found"}}')
            return
        self._echo()

    def do_PUT(self):
        self._echo()

    def _echo(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        seen = {"method": self.command, "path": self.path, "host": self.headers["Host"], "body": body.decode(),
                "asked": self.headers.get("X-Kalmetra-Request"), "type": self.headers.get("Content-Type"),
                "origin": self.headers.get("Origin")}
        data = json.dumps(seen).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def serve_in_thread(server) -> threading.Thread:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return thread


@pytest.fixture
def site(tmp_path: Path) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text('<div id="root"></div>', "utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", "utf-8")
    (tmp_path / "assets" / "app.css").write_text("a{}", "utf-8")
    (tmp_path.parent / "secret.txt").write_text("secret", "utf-8")
    return tmp_path


@pytest.fixture
def running(site):
    api = ThreadingHTTPServer(("127.0.0.1", 0), FakeApi)
    api.daemon_threads = True
    serve_in_thread(api)
    dashboard = DashboardServer(0, api.server_address[1], site)
    serve_in_thread(dashboard)
    yield dashboard
    dashboard.shutdown()
    dashboard.server_close()
    api.shutdown()
    api.server_close()


def call(dashboard, method="GET", path="/", headers=None, body=None):
    connection = HTTPConnection("127.0.0.1", dashboard.server_address[1], timeout=5)
    with closing(connection):
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()


def test_the_pages_come_from_the_site_and_the_start_page_is_never_cached(running):
    status, headers, body = call(running)
    assert (status, body) == (200, b'<div id="root"></div>')
    assert headers["Cache-Control"] == "no-cache"
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert call(running, path="/index.html")[0] == 200


def test_scripts_and_styles_have_their_types(running):
    assert call(running, path="/assets/app.js")[1]["Content-Type"].startswith("text/javascript")
    assert call(running, path="/assets/app.css")[1]["Content-Type"].startswith("text/css")


OUTSIDE = ["/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt", "/..%5csecret.txt"]


@pytest.mark.parametrize("path", OUTSIDE)
def test_nothing_outside_the_site_is_served(running, path):
    assert call(running, path=path)[0] in (403, 404)


def test_a_page_that_does_not_exist_is_not_found(running):
    assert call(running, path="/nowhere.html")[0] == 404


def test_the_requests_for_data_go_to_the_api_as_if_asked_of_it(running):
    status, _, body = call(running, "PUT", "/v1/care/preferences?x=1", {
        "Content-Type": "application/json", "X-Kalmetra-Request": "change-care-preferences"}, b'{"a": 1}')
    seen = json.loads(body)
    assert status == 200
    assert seen["method"] == "PUT" and seen["path"] == "/v1/care/preferences?x=1" and seen["body"] == '{"a": 1}'
    assert seen["asked"] == "change-care-preferences" and seen["type"] == "application/json"
    assert seen["host"].startswith("127.0.0.1:")
    assert seen["host"] != f"127.0.0.1:{running.server_address[1]}"


def test_the_answer_of_the_api_comes_back_whole_with_its_status_and_headers(running):
    status, headers, body = call(running, path="/v1/missing")
    assert (status, json.loads(body)) == (404, {"error": {"code": "not-found"}})
    assert call(running, path="/v1/anything")[1]["Cache-Control"] == "no-store"


def test_a_stream_comes_as_it_is_sent(running):
    status, headers, body = call(running, path="/v1/stream")
    assert status == 200 and headers["Content-Type"] == "text/event-stream"
    assert body == b"data: 0\n\ndata: 1\n\ndata: 2\n\n"


def test_an_api_that_is_not_there_is_told_at_once(site):
    with DashboardServer(0, 1, site) as dashboard:
        serve_in_thread(dashboard)
        status, _, body = call(dashboard, path="/v1/info")
        dashboard.shutdown()
    assert status == 502
    assert json.loads(body)["error"]["code"] == "api-unavailable"


def test_a_page_that_leaves_before_its_answer_writes_nothing_on_the_console(site, capfd):
    answered = threading.Event()

    class Watched(DashboardServer):
        def shutdown_request(self, request) -> None:
            super().shutdown_request(request)
            answered.set()

    with Watched(0, 1, site) as dashboard:
        serve_in_thread(dashboard)
        page = socket.create_connection(("127.0.0.1", dashboard.server_address[1]), timeout=5)
        page.sendall(b"GET /v1/info HTTP/1.0\r\n\r\n")
        page.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0))
        page.close()  # at once, as a browser tab that is closed while the API still opens
        assert answered.wait(10)
        dashboard.shutdown()

    assert capfd.readouterr().err == ""


@pytest.mark.parametrize("path", ["/", "/v1/info"])
def test_a_request_for_another_host_name_is_refused(running, path):
    assert call(running, path=path, headers={"Host": "attacker.example"})[0] == 403


def test_a_page_from_another_web_site_is_refused(running):
    assert call(running, headers={"Origin": "https://example.com"})[0] == 403
    assert call(running, headers={"Origin": "http://localhost:5173"})[0] == 200


def test_which_pages_read_the_data_is_for_the_api_to_say(running):
    status, _, body = call(running, path="/v1/care/alerts", headers={"Origin": "https://example.com"})

    assert (status, json.loads(body)["origin"]) == (200, "https://example.com")


def test_it_listens_only_on_this_computer(site):
    with DashboardServer(0, 1, site) as dashboard:
        assert dashboard.server_address[0] == "127.0.0.1"


def test_only_reading_pages_is_allowed_outside_the_data(running):
    assert call(running, "POST", "/")[0] == 405
    assert call(running, "PUT", "/index.html", body=b"x")[0] == 405


@pytest.mark.parametrize(("path", "size", "status"), [("/index.html", 200_000, 405), ("/v1/settings", 1_100_000, 413)])
def test_a_refusal_reaches_who_sent_a_body_that_is_never_read(running, path, size, status):
    with socket.create_connection(("127.0.0.1", running.server_address[1]), timeout=5) as client:
        client.sendall(f"PUT {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: {size}\r\n\r\n".encode())
        client.sendall(bytes(size))
        time.sleep(0.2)  # time for a connection closed too early to lose the answer
        assert client.recv(12) == f"HTTP/1.0 {status}".encode()


def test_closing_does_not_wait_for_a_page_that_follows_a_stream(site):
    class Endless(FakeApi):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            try:
                while True:
                    self.wfile.write(b": still here\n\n")
                    self.wfile.flush()
                    threading.Event().wait(0.05)
            except OSError:
                pass  # the dashboard closed

    api = ThreadingHTTPServer(("127.0.0.1", 0), Endless)
    api.daemon_threads = True
    serve_in_thread(api)
    dashboard = DashboardServer(0, api.server_address[1], site)
    serve_in_thread(dashboard)
    connection = HTTPConnection("127.0.0.1", dashboard.server_address[1], timeout=5)
    connection.request("GET", "/v1/stream")
    response = connection.getresponse()
    response.fp.readline()
    dashboard.shutdown()
    dashboard.server_close()
    connection.close()
    api.shutdown()
    api.server_close()


def raw(dashboard, request: bytes) -> bytes:
    with socket.create_connection(("127.0.0.1", dashboard.server_address[1]), timeout=5) as connection:
        connection.sendall(request)
        connection.shutdown(socket.SHUT_WR)
        data = b""
        while chunk := connection.recv(65536):
            data += chunk
    return data


@pytest.mark.parametrize("length", [b"abc", b"-5", b"99999999999"])
def test_a_size_that_makes_no_sense_is_refused_without_breaking_the_service(running, length):
    head = b"PUT /v1/care/preferences HTTP/1.0\r\nHost: 127.0.0.1\r\nContent-Length: "
    answer = raw(running, head + length + b"\r\n\r\nxx")
    assert answer.split(b" ")[1] in (b"400", b"413")
    assert call(running, path="/")[0] == 200


def test_a_body_in_pieces_is_refused_instead_of_being_dropped(running):
    answer = raw(running, b"PUT /v1/care/preferences HTTP/1.1\r\nHost: 127.0.0.1\r\nTransfer-Encoding: chunked\r\n\r\n"
                          b"2\r\nxx\r\n0\r\n\r\n")
    assert answer.split(b" ")[1] == b"411"


def test_a_request_that_never_finishes_is_given_up_on(site, monkeypatch):
    monkeypatch.setattr("kalmetra_dashboard.server._Handler.timeout", 0.3)
    api = ThreadingHTTPServer(("127.0.0.1", 0), FakeApi)
    serve_in_thread(api)
    with DashboardServer(0, api.server_address[1], site) as dashboard:
        serve_in_thread(dashboard)
        with socket.create_connection(("127.0.0.1", dashboard.server_address[1]), timeout=5) as connection:
            connection.sendall(b"PUT /v1/x HTTP/1.0\r\nHost: 127.0.0.1\r\nContent-Length: 1000\r\n\r\nabc")
            assert connection.recv(65536).split(b" ")[1] == b"408"
        assert call(dashboard, path="/")[0] == 200
        dashboard.shutdown()
    api.shutdown()
    api.server_close()


def test_the_error_of_the_dashboard_carries_a_code_and_no_text_to_show(running):
    body = json.loads(call(running, "POST", "/")[2])
    assert body == {"error": {"code": "method-not-allowed"}}


def test_the_headers_the_api_sets_are_not_set_twice(running):
    headers = call(running, path="/v1/anything")[1]
    assert list(headers).count("X-Content-Type-Options") <= 1


def test_the_description_of_the_api_is_also_at_the_address_of_the_dashboard(running):
    status, _, body = call(running, path="/openapi.json")

    assert (status, json.loads(body)["path"]) == (200, "/openapi.json")


def test_the_program_says_which_address_to_open(monkeypatch, capsys):
    def interrupted(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(DashboardServer, "serve_forever", interrupted)

    assert main(["--port", "0", "--api-port", "8721"]) == 0
    assert capsys.readouterr().out == "kalmetra-dashboard: http://127.0.0.1:0 (API: http://127.0.0.1:8721)\n"


def test_the_help_tells_the_usual_ports(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    told = capsys.readouterr().out

    assert "8730" in told and "8720" in told
