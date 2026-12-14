import pytest
from fastapi.testclient import TestClient

from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.application.ports import ReleaseSourceUnavailable
from kalmetra.application.updates import UpdateChecker
from kalmetra.domain.updates import Release
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, load_translator
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game
from tests.unit.http_api.test_history_api import FakeHistory

PAGE = "https://github.com/norisilva/kalmetra/releases/tag/v1.1.0"
ASK = {"X-Kalmetra-Request": "check-update"}
COMMAND = "python -m pip install --upgrade kalmetra"


def client_with(releases: FakeReleases, language: str = "en") -> TestClient:
    app = create_app(FakeHistory(), load_translator(language), version="1.0.0",
                     locales=LocaleCatalogs((CORE_CATALOG,), "en"), dashboard_directory=None,
                     updates=UpdateChecker("1.0.0", releases, COMMAND),
                     settings=FakeSettings(), game=fake_game(), folder=FakeFolder())
    return TestClient(app, base_url="http://127.0.0.1:8720", raise_server_exceptions=False)


def test_a_newer_release_comes_with_its_page_notes_and_how_to_update():
    response = client_with(FakeReleases(Release("1.1.0", PAGE, "Faster index."))).get("/v1/update", headers=ASK)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == {"current_version": "1.0.0", "latest_version": "1.1.0", "newer": True,
                               "release_url": PAGE, "notes": "Faster index.", "upgrade_command": COMMAND}


def test_with_no_release_yet_there_is_nothing_newer():
    response = client_with(FakeReleases(None)).get("/v1/update", headers=ASK)

    assert response.json() == {"current_version": "1.0.0", "latest_version": None, "newer": False,
                               "release_url": None, "notes": None, "upgrade_command": COMMAND}


@pytest.mark.parametrize("headers", [{}, {"X-Kalmetra-Request": "yes"}], ids=["missing", "other"])
def test_github_is_asked_only_by_a_request_that_says_so(headers):
    releases = FakeReleases(Release("1.1.0", PAGE, ""))

    response = client_with(releases).get("/v1/update", headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "update-check-not-asked"
    assert releases.asked == 0


def test_a_releases_page_out_of_reach_is_told_in_the_users_language():
    response = client_with(FakeReleases(failure=ReleaseSourceUnavailable("timed out")), "pt-BR").get(
        "/v1/update", headers=ASK)

    assert response.status_code == 503
    assert response.json() == {"error": {"code": "update-source-unavailable",
                                         "message": "Não foi possível consultar a página de versões do Kalmetra. "
                                                    "Tente de novo mais tarde."}}


def test_a_web_page_is_not_allowed_to_send_the_header():
    response = client_with(FakeReleases()).options("/v1/update", headers={
        "Origin": "https://example.com", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "x-kalmetra-request"})

    assert (response.status_code, response.json()["error"]["code"]) == (403, "invalid-origin")
    assert "Access-Control-Allow-Origin" not in response.headers


def test_the_portable_program_has_no_command_to_update():
    app = create_app(FakeHistory(), load_translator("en"), version="1.0.0",
                     locales=LocaleCatalogs((CORE_CATALOG,), "en"), dashboard_directory=None,
                     updates=UpdateChecker("1.0.0", FakeReleases(Release("1.1.0", PAGE, "")), None),
                     settings=FakeSettings(), game=fake_game(), folder=FakeFolder())

    response = TestClient(app, base_url="http://127.0.0.1:8720").get("/v1/update", headers=ASK)

    assert response.json()["upgrade_command"] is None
