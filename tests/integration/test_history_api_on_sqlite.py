import pytest
from fastapi.testclient import TestClient

from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.adapters.outbound.sqlite.history_reader import SqliteHistoryReader
from kalmetra.adapters.outbound.sqlite.session_store import SqliteSessionStore
from kalmetra.application.updates import UpdateChecker
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, load_translator
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game
from tests.history_data import key_of, session


@pytest.fixture
def client(tmp_path) -> TestClient:
    with SqliteSessionStore(tmp_path / "kalmetra.db", tmp_path) as store:
        store.replace(str(tmp_path / "a.f1pcap"), "v1", [session("aa", 0)])
    app = create_app(SqliteHistoryReader(tmp_path / "kalmetra.db"), load_translator("en"), version="0.2.0",
                     locales=LocaleCatalogs((CORE_CATALOG,), "en"), dashboard_directory=None,
                     updates=UpdateChecker("0.2.0", FakeReleases(), "update"),
                     settings=FakeSettings(), game=fake_game(), folder=FakeFolder())
    return TestClient(app, base_url="http://127.0.0.1:8720", raise_server_exceptions=False)


def test_a_session_round_trips_through_its_id(client):
    listed = client.get("/v1/sessions").json()["sessions"][0]

    assert listed["id"] == str(key_of("aa", 0))
    assert client.get(f"/v1/sessions/{listed['id']}").json()["track"] == "jeddah"
    assert len(client.get(f"/v1/sessions/{listed['id']}/laps").json()["laps"]) == 3


@pytest.mark.parametrize("params", [{"since": "9999-12-31T23:59:59Z"}, {"until": "0001-01-01T00:00:00"},
                                    {"since": "9999-12-31T23:59:59-03:00"}])
def test_times_at_the_ends_of_the_calendar_are_answered(client, params):
    response = client.get("/v1/sessions", params=params)

    assert response.status_code == 200 and "sessions" in response.json()


@pytest.mark.parametrize("session_id", ["f1_25.aa.99999999999999999", "f1_25.aa.0001"])
def test_an_id_out_of_range_is_not_found(client, session_id):
    response = client.get(f"/v1/sessions/{session_id}")

    assert (response.status_code, response.json()["error"]["code"]) == (404, "session-not-found")
