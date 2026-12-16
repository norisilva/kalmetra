import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from kalmetra.adapters.inbound.http_api.app import SharedReading, create_app
from kalmetra.application.updates import UpdateChecker
from kalmetra.i18n.translator import load_translator
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game
from tests.unit.http_api.test_history_api import CATALOGS, FakeHistory

OVERLAY = "https://overlay.example"


def live_router(refuse) -> APIRouter:
    router = APIRouter(prefix="/v1/live")
    router.add_api_route("/alerts", lambda: {"state": "playing"}, methods=["GET", "PUT"])
    return router


@pytest.fixture
def client() -> TestClient:
    app = create_app(FakeHistory(), load_translator("en"), version="1.0.0", locales=CATALOGS,
                     updates=UpdateChecker("1.0.0", FakeReleases(), None), settings=FakeSettings(), game=fake_game(),
                     folder=FakeFolder(), modules={"live": live_router},
                     shared=SharedReading(frozenset({OVERLAY}), ("/v1/live/alerts", "/v1/locales")))
    return TestClient(app, base_url="http://127.0.0.1:8720")


@pytest.mark.parametrize("path", ["/v1/live/alerts", "/v1/locales", "/v1/locales/en"])
def test_a_page_of_an_allowed_address_reads_what_is_shared(client, path):
    response = client.get(path, headers={"Origin": OVERLAY})

    assert response.status_code == 200
    assert (response.headers["Access-Control-Allow-Origin"], response.headers["Vary"]) == (OVERLAY, "Origin")


@pytest.mark.parametrize(("method", "path", "origin"), [
    ("GET", "/v1/sessions", OVERLAY),  # the history is not shared
    ("GET", "/v1/settings", OVERLAY),
    ("GET", "/v1/live/alerts-of-another", OVERLAY),
    ("PUT", "/v1/live/alerts", OVERLAY),
    ("OPTIONS", "/v1/live/alerts", OVERLAY),
    ("GET", "/v1/live/alerts", "https://other.example"),
    ("GET", "/v1/live/alerts", "http://overlay.example"),
    ("GET", "/v1/live/alerts", "https://overlay.example.attacker.example"),
    ("GET", "/v1/live/alerts", "null"),
])
def test_nothing_else_is_open_to_it_nor_to_any_other_address(client, method, path, origin):
    response = client.request(method, path, headers={"Origin": origin})

    assert (response.status_code, response.json()["error"]["code"]) == (403, "invalid-origin")
    assert "Access-Control-Allow-Origin" not in response.headers


def test_another_page_of_this_computer_is_served_but_reads_nothing_unless_allowed(client):
    response = client.get("/v1/live/alerts", headers={"Origin": "http://localhost:3000"})

    assert response.status_code == 200 and "Access-Control-Allow-Origin" not in response.headers
