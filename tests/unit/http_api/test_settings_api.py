import pytest
from fastapi.testclient import TestClient

from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.application.updates import UpdateChecker
from kalmetra.domain.settings import Settings
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, load_translator
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game
from tests.unit.http_api.test_history_api import FakeHistory

ASK = {"X-Kalmetra-Request": "change-settings"}
TOGETHER = {"telemetry_port": 20778, "forward_port": 20777, "configure_game": True}


def client_with(settings: FakeSettings, language: str = "en") -> TestClient:
    app = create_app(FakeHistory(), load_translator(language), version="1.0.0",
                     locales=LocaleCatalogs((CORE_CATALOG,), "en"), dashboard_directory=None,
                     updates=UpdateChecker("1.0.0", FakeReleases(None), None), settings=settings, game=fake_game(), folder=FakeFolder())
    return TestClient(app, base_url="http://127.0.0.1:8720", raise_server_exceptions=False)


def test_the_screen_is_told_which_game_is_recorded_its_port_and_whether_kalmetra_can_set_it_up():
    response = client_with(FakeSettings()).get("/v1/settings/game")

    assert response.status_code == 200
    assert response.json() == {"id": "f1_25", "default_port": 20777, "can_configure": True}


def test_the_settings_are_read_as_saved():
    response = client_with(FakeSettings(Settings(20778, 20777, True))).get("/v1/settings")

    assert response.status_code == 200
    assert response.json() == TOGETHER


def test_new_settings_are_saved_and_sent_back():
    settings = FakeSettings()

    response = client_with(settings).put("/v1/settings", json=TOGETHER, headers=ASK)

    assert response.status_code == 200
    assert response.json() == TOGETHER
    assert response.headers["Cache-Control"] == "no-store"
    assert settings.saved == Settings(20778, 20777, True)


@pytest.mark.parametrize("headers", [{}, {"X-Kalmetra-Request": "check-update"}], ids=["missing", "other"])
def test_only_a_request_that_says_so_changes_the_settings(headers):
    settings = FakeSettings()

    response = client_with(settings).put("/v1/settings", json=TOGETHER, headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "settings-change-not-asked"
    assert settings.saved == Settings()


@pytest.mark.parametrize(("body", "code"), [
    ({**TOGETHER, "forward_port": 20778}, "settings-same-port"),
    ({**TOGETHER, "telemetry_port": 0}, "settings-invalid-port"),
    ({**TOGETHER, "telemetry_port": 70000}, "settings-invalid-port"),
])
def test_settings_that_cannot_work_are_refused_and_nothing_is_saved(body, code):
    settings = FakeSettings()

    response = client_with(settings, "pt-BR").put("/v1/settings", json=body, headers=ASK)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert settings.saved == Settings()


@pytest.mark.parametrize("body", [{"telemetry_port": 20777}, {**TOGETHER, "telemetry_port": "20777"},
                                  {**TOGETHER, "configure_game": "yes"}], ids=["missing", "text-port", "text-choice"])
def test_every_setting_must_be_sent_with_its_own_type(body):
    response = client_with(FakeSettings()).put("/v1/settings", json=body, headers=ASK)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid-request"


def test_no_other_web_site_can_send_the_change():
    # Changing needs the header, which a page can send here only after a CORS preflight, which is refused.
    response = client_with(FakeSettings()).options("/v1/settings", headers={
        "Origin": "https://example.com", "Access-Control-Request-Method": "PUT",
        "Access-Control-Request-Headers": "x-kalmetra-request, content-type"})

    assert (response.status_code, response.json()["error"]["code"]) == (403, "invalid-origin")
    assert "access-control-allow-origin" not in response.headers
