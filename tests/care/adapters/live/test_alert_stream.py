"""The stream over a real server: a test client would wait for an answer that never ends."""
import json
import threading
import time
from http.client import HTTPConnection

import pytest
import uvicorn

from kalmetra.adapters.inbound.http_api import server as api_server
from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.application.updates import UpdateChecker
from kalmetra.care.adapters.http_api import care_router
from kalmetra.care.adapters.live.board_sender import BoardSender
from kalmetra.care.adapters.live.live_alerts_api import LiveAlertsApi
from kalmetra.care.adapters.live.live_board import board_port
from kalmetra.care.domain.alerts import Alert, Topic
from kalmetra.i18n.translator import LocaleCatalogs, load_translator
from kalmetra.main import LOCALE_PACKAGES
from tests.care.adapters.test_http_api import Store
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game
from tests.unit.http_api.test_history_api import FakeHistory


def blue_flag() -> Alert:
    now = time.time()
    return Alert(Topic.FLAG, "care.alert.blue_flag", 2, now, now + 1.0)


class Reader:
    """A page that follows the alerts."""

    def __init__(self, port: int) -> None:
        self.connection = HTTPConnection("127.0.0.1", port, timeout=5)
        self.connection.request("GET", "/v1/care/alerts/stream")
        self.response = self.connection.getresponse()

    def next_board(self) -> dict:
        while True:
            line = self.response.readline().decode()
            assert line, "the stream ended"
            if line.startswith("data: "):
                return json.loads(line.removeprefix("data: "))

    def until(self, wanted) -> dict:
        while not wanted(board := self.next_board()):
            pass
        return board

    def close(self) -> None:
        self.response.close()
        self.connection.close()


class LiveApi:
    def __init__(self, boards=None) -> None:
        self.watched: list[bool] = []
        self.boards = board_port(0) if boards is None else boards
        live = LiveAlertsApi(self.boards or None, self.watched.append)
        app = create_app(FakeHistory(), load_translator("en", LOCALE_PACKAGES), version="1.0.0",
                         locales=LocaleCatalogs(LOCALE_PACKAGES, "en"),
                         updates=UpdateChecker("1.0.0", FakeReleases(None), None), settings=FakeSettings(),
                         game=fake_game(), folder=FakeFolder(),
                         modules={"care": lambda refuse: care_router(Store(), refuse, live)})
        listener = api_server.local_listener(0)
        self.port = listener.getsockname()[1]
        self.server = uvicorn.Server(api_server.server_config(app))
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [listener]})
        self.thread.start()
        self.sender = BoardSender(self.boards.getsockname()[1]) if self.boards else None

    def get(self, path: str) -> tuple[int, dict]:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request("GET", path)
        response = connection.getresponse()
        answer = response.status, json.loads(response.read())
        connection.close()
        return answer

    def close(self) -> None:
        if self.sender is not None:
            self.sender.close()
        self.server.should_exit = True
        self.thread.join(10)
        assert not self.thread.is_alive()


@pytest.fixture
def api():
    api = LiveApi()
    yield api
    api.close()


def eventually(happened) -> bool:
    deadline = time.monotonic() + 5
    while not happened() and time.monotonic() < deadline:
        time.sleep(0.01)
    return happened()


def test_whoever_follows_gets_what_holds_now_and_then_each_change(api):
    api.sender.tick(playing=True, enabled=True)
    api.sender.announce(blue_flag())
    assert eventually(lambda: api.get("/v1/care/alerts")[1]["alerts"])
    page = Reader(api.port)
    assert page.response.getheader("Content-Type").startswith("text/event-stream")
    assert page.response.getheader("Cache-Control") == "no-store"
    assert [alert["alert"] for alert in page.next_board()["alerts"]] == ["blue_flag"]
    api.sender.end(Topic.FLAG)
    assert page.next_board() == {"schema": "kalmetra.care.alerts.v1", "state": "playing", "alerts": []}
    page.close()


def test_every_page_gets_every_change(api):
    pages = [Reader(api.port) for _ in range(3)]
    for page in pages:
        assert page.next_board()["state"] == "absent"
    api.sender.announce(blue_flag())
    for page in pages:
        assert page.next_board()["alerts"]
        page.close()


def test_a_recorder_that_dies_is_told_to_who_follows(api):
    api.sender.announce(blue_flag())
    page = Reader(api.port)
    page.until(lambda board: board["alerts"])
    assert page.until(lambda board: board["state"] == "absent")["alerts"] == []  # nothing else came
    page.close()


def test_it_says_when_somebody_follows_and_when_nobody_does_any_more(api):
    assert api.watched == []
    pages = [Reader(api.port), Reader(api.port)]
    for page in pages:
        page.next_board()
    assert api.watched == [True]
    pages[0].close()
    time.sleep(0.2)
    assert api.watched == [True]
    pages[1].close()
    assert eventually(lambda: api.watched == [True, False])


def test_closing_the_api_does_not_wait_for_who_follows():
    api = LiveApi()
    page = Reader(api.port)
    page.next_board()
    started = time.monotonic()
    api.close()
    assert time.monotonic() - started < 3.0
    page.close()


def test_without_a_port_for_the_alerts_the_api_still_answers():
    api = LiveApi(boards=False)
    assert api.get("/v1/care/alerts") == (200, {"schema": "kalmetra.care.alerts.v1", "state": "absent", "alerts": []})
    api.close()


def test_a_page_of_another_web_site_cannot_follow_the_alerts(api):
    connection = HTTPConnection("127.0.0.1", api.port, timeout=5)
    connection.request("GET", "/v1/care/alerts/stream", headers={"Origin": "https://example.com"})
    assert connection.getresponse().status == 403
    connection.close()
