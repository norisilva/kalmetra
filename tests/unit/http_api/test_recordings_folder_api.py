from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.application.updates import UpdateChecker
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, load_translator
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game
from tests.unit.http_api.test_history_api import FakeHistory

ASK = {"X-Kalmetra-Request": "open-folder"}
FOLDER = Path("C:/Users/driver/AppData/Local/Kalmetra/recordings")


def client_with(folder: FakeFolder) -> TestClient:
    app = create_app(FakeHistory(), load_translator("en"), version="1.0.0",
                     locales=LocaleCatalogs((CORE_CATALOG,), "en"), dashboard_directory=None,
                     updates=UpdateChecker("1.0.0", FakeReleases(None), None), settings=FakeSettings(),
                     game=fake_game(), folder=folder)
    return TestClient(app, base_url="http://127.0.0.1:8720", raise_server_exceptions=False)


def test_the_recordings_folder_is_told():
    response = client_with(FakeFolder(FOLDER)).get("/v1/recordings/folder")

    assert response.status_code == 200
    assert response.json() == {"path": str(FOLDER)}


def test_asked_with_the_header_the_folder_opens_on_this_computer():
    folder = FakeFolder(FOLDER)

    response = client_with(folder).post("/v1/recordings/folder/open", headers=ASK)

    assert response.status_code == 200
    assert response.json() == {"path": str(FOLDER)}
    assert folder.opened == 1


@pytest.mark.parametrize("headers", [{}, {"X-Kalmetra-Request": "change-settings"}], ids=["missing", "other"])
def test_without_the_header_nothing_opens(headers):
    folder = FakeFolder(FOLDER)

    response = client_with(folder).post("/v1/recordings/folder/open", headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "folder-open-not-asked"
    assert folder.opened == 0


def test_a_folder_that_cannot_be_opened_is_told():
    response = client_with(FakeFolder(FOLDER, failure=OSError("no file manager"))).post(
        "/v1/recordings/folder/open", headers=ASK)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "folder-not-opened"
