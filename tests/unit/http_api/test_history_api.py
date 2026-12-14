from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.domain.history import (
    CarSummary,
    LapSummary,
    PlayerResult,
    SessionFilter,
    SessionKey,
    SessionPage,
    StoredSession,
)
from kalmetra.application.updates import UpdateChecker
from kalmetra.i18n.translator import LocaleCatalogs, load_translator
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game

CATALOGS = LocaleCatalogs(("kalmetra.locales", "kalmetra.games.f1_25.locales"), default_language="pt-BR")

KEY = SessionKey("f1_25", "bc669339a25c924e", 1_797_181_509_250)
STORED = StoredSession(KEY, part=1, ended_at_ms=1_797_182_847_250, packet_count=555_266, finished=True,
                       category="race", session_type="race", track="jeddah", online=False,
                       extras=(("car", "f1-26"), ("total_laps", "13")),
                       player=PlayerResult(0, final_position=2, best_lap_ms=91234, laps_completed=13))
CARS = (CarSummary(0, True, False, "Owner", "476", 2, 5, 13, 91234, 1342500, 5000, "finished"),
        CarSummary(1, False, False, None, "477"))
LAPS = (LapSummary(0, 1, 91500, (30100, 31200, 30200), True, 310), LapSummary(1, 1, 92000, (30000, 31000), False))


class FakeHistory:
    def __init__(self) -> None:
        self.asked: list[tuple] = []

    def sessions(self, session_filter: SessionFilter, limit: int, offset: int) -> SessionPage:
        self.asked.append((session_filter, limit, offset))
        return SessionPage((STORED,), total=7)

    def session(self, key: SessionKey) -> StoredSession | None:
        return STORED if key == KEY else None

    def cars(self, key: SessionKey):
        return CARS if key == KEY else None

    def laps(self, key: SessionKey, car_index: int | None):
        self.asked.append((key, car_index))
        return tuple(lap for lap in LAPS if car_index in (None, lap.car_index)) if key == KEY else None


@pytest.fixture
def history() -> FakeHistory:
    return FakeHistory()


def client_for(history, language: str = "en", host: str = "127.0.0.1:8720", dashboard=None) -> TestClient:
    app = create_app(history, load_translator(language), version="0.2.0", locales=CATALOGS,
                     dashboard_directory=dashboard, updates=UpdateChecker("0.2.0", FakeReleases(), "update"),
                     settings=FakeSettings(), game=fake_game(), folder=FakeFolder())
    return TestClient(app, base_url=f"http://{host}", raise_server_exceptions=False)


SESSION_JSON = {
    "id": "f1_25.bc669339a25c924e.1797181509250", "game": "f1_25", "session_label": "bc669339a25c924e", "part": 1,
    "started_at": "2026-12-13T17:05:09.250Z", "ended_at": "2026-12-13T17:27:27.250Z", "packet_count": 555266,
    "finished": True, "category": "race", "session_type": "race", "track": "jeddah", "online": False,
    "extras": {"car": "f1-26", "total_laps": "13"},
    "player": {"car_index": 0, "final_position": 2, "best_lap_ms": 91234, "laps_completed": 13},
}


def test_the_api_says_what_it_is(history):
    assert client_for(history).get("/v1/info").json() == {"name": "kalmetra", "version": "0.2.0", "api_version": 1}


def test_sessions_are_listed_a_page_at_a_time(history):
    response = client_for(history).get("/v1/sessions", params={"limit": 10, "offset": 20})

    assert response.status_code == 200
    assert response.json() == {"sessions": [SESSION_JSON], "total": 7, "limit": 10, "offset": 20}
    assert history.asked == [(SessionFilter(), 10, 20)]


def test_filters_reach_the_history(history):
    client_for(history).get("/v1/sessions", params={
        "game": "f1_25", "category": "race", "session_type": "race", "track": "jeddah", "online": "false",
        "finished": "true", "since": "2026-12-13T17:05:09.250Z", "until": "2026-12-13T20:05:09+03:00",
    })

    assert history.asked == [(SessionFilter("f1_25", "race", "race", "jeddah", online=False, finished=True,
                                            since_ms=1_797_181_509_250, until_ms=1_797_181_509_000), 50, 0)]


def test_a_time_without_zone_is_taken_as_utc(history):
    client_for(history).get("/v1/sessions", params={"since": "2026-12-13T17:05:09.250"})

    assert history.asked[0][0].since_ms == 1_797_181_509_250


def test_one_session_comes_with_its_cars(history):
    response = client_for(history).get(f"/v1/sessions/{KEY}")

    assert response.status_code == 200
    assert response.json() == SESSION_JSON | {"cars": [
        {"car_index": 0, "is_player": True, "is_ai": False, "driver_name": "Owner", "team": "476",
         "final_position": 2, "grid_position": 5, "laps_completed": 13, "best_lap_ms": 91234,
         "total_time_ms": 1342500, "penalty_ms": 5000, "result": "finished"},
        {"car_index": 1, "is_player": False, "is_ai": False, "driver_name": None, "team": "477",
         "final_position": None, "grid_position": None, "laps_completed": None, "best_lap_ms": None,
         "total_time_ms": None, "penalty_ms": None, "result": None},
    ]}


def test_laps_of_a_session_can_be_narrowed_to_one_car(history):
    client = client_for(history)

    assert client.get(f"/v1/sessions/{KEY}/laps").json() == {"laps": [
        {"car_index": 0, "lap_number": 1, "lap_time_ms": 91500, "sector_times_ms": [30100, 31200, 30200],
         "valid": True, "top_speed_kmh": 310},
        {"car_index": 1, "lap_number": 1, "lap_time_ms": 92000, "sector_times_ms": [30000, 31000], "valid": False,
         "top_speed_kmh": None},
    ]}
    assert [lap["car_index"] for lap in client.get(f"/v1/sessions/{KEY}/laps", params={"car": 1}).json()["laps"]] == [1]


@pytest.mark.parametrize("path", [f"/v1/sessions/f1_25.bc669339a25c924e.1", "/v1/sessions/not-a-key",
                                  "/v1/sessions/f1_25.bc669339a25c924e.1/laps"])
def test_an_unknown_session_is_not_found_in_the_users_language(history, path):
    response = client_for(history, "pt-BR").get(path)

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "session-not-found",
                                         "message": "Essa sessão não está no histórico."}}


def test_a_bad_parameter_names_the_parameter(history):
    response = client_for(history).get("/v1/sessions", params={"limit": 0, "online": "maybe"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid-request"
    assert "limit" in response.json()["error"]["message"] and "online" in response.json()["error"]["message"]


def test_the_api_only_reads(history):
    response = client_for(history).post("/v1/sessions", json={})

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method-not-allowed"


def test_an_unknown_address_is_not_found(history):
    response = client_for(history).get("/v2/anything")

    assert (response.status_code, response.json()["error"]["code"]) == (404, "not-found")


@pytest.mark.parametrize("host", ["localhost:8720", "127.0.0.1"])
def test_local_host_names_are_served(history, host):
    assert client_for(history, host=host).get("/v1/info").status_code == 200


def test_a_request_for_another_host_name_is_refused(history):
    # A web page can point its own name at 127.0.0.1 to read local services from the browser.
    response = client_for(history, host="attacker.example:8720").get("/v1/sessions")

    assert (response.status_code, response.json()["error"]["code"]) == (403, "invalid-host")
    assert history.asked == []


@pytest.mark.parametrize("origin", ["https://attacker.example", "http://127.0.0.1.attacker.example:8720", "null", "http://[::1"])
def test_a_request_sent_by_another_site_is_refused(history, origin):
    response = client_for(history).get("/v1/sessions", headers={"Origin": origin})

    assert (response.status_code, response.json()["error"]["code"]) == (403, "invalid-origin")
    assert history.asked == []


@pytest.mark.parametrize("origin", ["http://127.0.0.1:8720", "http://localhost:5173"])
def test_a_request_sent_by_a_local_page_is_served(history, origin):
    assert client_for(history).get("/v1/info", headers={"Origin": origin}).status_code == 200


def test_the_api_description_is_served_without_pages_that_load_scripts_from_outside(history):
    client = client_for(history)

    assert "/v1/sessions" in client.get("/openapi.json").json()["paths"]
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


class BrokenHistory(FakeHistory):
    def sessions(self, session_filter, limit, offset):
        raise RuntimeError("disk on fire")


def test_an_unexpected_failure_keeps_the_error_shape(history):
    response = client_for(BrokenHistory(), "pt-BR").get("/v1/sessions")

    assert response.status_code == 500
    assert response.json() == {"error": {"code": "internal-error",
                                         "message": "A API do histórico falhou. Os detalhes estão na janela onde roda o kalmetra api."}}


def test_an_offset_too_large_is_a_bad_parameter(history):
    response = client_for(history).get("/v1/sessions", params={"offset": 10**20})

    assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid-request")


def test_the_api_description_shows_the_error_shape_it_sends(history):
    description = client_for(history).get("/openapi.json").json()
    responses = description["paths"]["/v1/sessions/{session_id}"]["get"]["responses"]

    assert {"403", "404", "405", "422", "500"} <= responses.keys()
    assert responses["422"]["content"]["application/json"]["schema"]["$ref"].endswith("/Error")
    assert "HTTPValidationError" not in description["components"]["schemas"]


def test_an_address_ending_in_a_slash_is_not_redirected(history):
    response = client_for(history).get("/v1/sessions/", follow_redirects=False)

    assert (response.status_code, response.json()["error"]["code"]) == (404, "not-found")


def test_a_session_without_the_player_says_so(history):
    class Spectated(FakeHistory):
        def sessions(self, session_filter, limit, offset):
            return SessionPage((replace(STORED, player=None),), total=1)

    assert client_for(Spectated()).get("/v1/sessions").json()["sessions"][0]["player"] is None


def test_the_languages_on_offer_and_the_one_kalmetra_runs_in(history):
    assert client_for(history).get("/v1/locales").json() == {"languages": ["en", "pt-BR"], "default": "pt-BR"}


def test_a_language_comes_whole_for_the_dashboard(history):
    response = client_for(history).get("/v1/locales/pt-BR")

    assert response.status_code == 200
    messages = response.json()["messages"]
    assert messages["index.added"] == "Histórico atualizado com {file}." and "f1_25.track.jeddah" in messages


def test_an_unknown_language_is_not_found(history):
    response = client_for(history).get("/v1/locales/xx")

    assert (response.status_code, response.json()["error"]["code"]) == (404, "language-not-found")


@pytest.fixture
def dashboard(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Kalmetra</title>", "utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", "utf-8")
    return tmp_path


def test_the_dashboard_is_served_at_the_root(history, dashboard):
    client = client_for(history, dashboard=dashboard)

    page = client.get("/")
    assert page.status_code == 200 and "<title>Kalmetra</title>" in page.text
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/v1/info").status_code == 200


def test_scripts_are_served_as_javascript_whatever_windows_says(history, dashboard, monkeypatch):
    # Windows takes file types from the registry, where an editor can leave .js as text/plain.
    import mimetypes

    mimetypes.init()
    monkeypatch.setitem(mimetypes.types_map, ".js", mimetypes.types_map[".js"])
    mimetypes.add_type("text/plain", ".js")
    response = client_for(history, dashboard=dashboard).get("/assets/app.js")

    assert response.headers["content-type"].startswith("text/javascript")


def test_the_page_is_checked_again_after_an_update(history, dashboard):
    client = client_for(history, dashboard=dashboard)

    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get("/assets/app.js").headers


def test_the_dashboard_loads_nothing_from_outside(history, dashboard):
    policy = client_for(history, dashboard=dashboard).get("/").headers["content-security-policy"]

    assert "default-src 'self'" in policy and "frame-ancestors 'none'" in policy
    assert "http" not in policy


def test_the_dashboard_keeps_the_host_check(history, dashboard):
    response = client_for(history, host="attacker.example", dashboard=dashboard).get("/")

    assert (response.status_code, response.json()["error"]["code"]) == (403, "invalid-host")


def test_a_missing_dashboard_file_keeps_the_error_shape(history, dashboard):
    response = client_for(history, dashboard=dashboard).get("/assets/missing.js")

    assert (response.status_code, response.json()["error"]["code"]) == (404, "not-found")


def test_without_a_built_dashboard_the_api_still_serves(history):
    client = client_for(history, dashboard=None)

    assert client.get("/").status_code == 404 and client.get("/v1/info").status_code == 200
