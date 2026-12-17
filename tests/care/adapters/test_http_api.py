import pytest
from fastapi.testclient import TestClient

from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.application.updates import UpdateChecker
from kalmetra.care.adapters.http_api import care_router
from kalmetra.care.adapters.live.live_care_api import LiveCareApi
from kalmetra.care.application.alert_rules import ALERT_SPECS
from kalmetra.care.application.ports import PreferencesDamaged, PreferencesUnavailable
from kalmetra.care.domain.preferences import CarePreferences
from kalmetra.i18n.translator import LocaleCatalogs, load_translator
from kalmetra.main import LOCALE_PACKAGES
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game
from tests.unit.http_api.test_history_api import FakeHistory

ASK = {"X-Kalmetra-Request": "change-care-preferences"}
REST = {"car_alongside_repeat": 1.5, "break_every": 60, "large_text": False, "read_out": True}
QUIET = {"enabled": True, "sound": False, "volume": 30, "muted": ["blue_flag", "yellow_flag"],
         "car_alongside_repeat": 0, "break_every": 90, "large_text": True, "read_out": False}


class Store:
    def __init__(self) -> None:
        self.saved = CarePreferences()
        self.unavailable = False
        self.load_error: PreferencesUnavailable | None = None

    def load(self) -> CarePreferences | None:
        if self.load_error is not None:
            raise self.load_error
        return self.saved

    def save(self, preferences: CarePreferences) -> None:
        if self.unavailable:
            raise PreferencesUnavailable("newer file")
        self.saved = preferences


def client_with(store: Store, language: str = "en") -> TestClient:
    app = create_app(FakeHistory(), load_translator(language, LOCALE_PACKAGES), version="1.0.0",
                     locales=LocaleCatalogs(LOCALE_PACKAGES, "en"),
                     updates=UpdateChecker("1.0.0", FakeReleases(None), None), settings=FakeSettings(),
                     game=fake_game(), folder=FakeFolder(),
                     modules={"care": lambda refuse: care_router(store, refuse, LiveCareApi(None))})
    return TestClient(app, base_url="http://127.0.0.1:8720", raise_server_exceptions=False)


def test_the_preferences_are_read_as_saved():
    response = client_with(Store()).get("/v1/care/preferences")
    assert response.status_code == 200
    assert response.json() == {"enabled": True, "sound": True, "volume": 70, "muted": [], **REST}


@pytest.mark.parametrize("error", [None, PreferencesDamaged("not a database")])
def test_with_nothing_to_read_it_offers_the_defaults_which_saving_then_keeps(error):
    store = Store()
    store.saved, store.load_error = None, error
    response = client_with(store).get("/v1/care/preferences")
    assert response.status_code == 200
    assert response.json() == {"enabled": True, "sound": True, "volume": 70,
                               "muted": ["lap_invalidated", "track_limit_warning"], **REST}


def test_preferences_that_cannot_be_read_now_are_never_shown_as_the_defaults():
    store = Store()
    store.load_error = PreferencesUnavailable("newer file")
    response = client_with(store).get("/v1/care/preferences")
    assert (response.status_code, response.json()["error"]["code"]) == (503, "care-preferences-unavailable")


def test_an_alert_that_no_longer_exists_never_locks_the_screen():
    store = Store()
    store.saved = CarePreferences(muted=frozenset({"old_alert", "blue_flag"}))
    client = client_with(store)
    read = client.get("/v1/care/preferences").json()
    assert read["muted"] == ["blue_flag"]
    assert client.put("/v1/care/preferences", json={**read, "volume": 20}, headers=ASK).status_code == 200


def test_every_alert_there_is_can_be_listed_the_most_urgent_first():
    response = client_with(Store()).get("/v1/care/preferences/alerts")
    assert response.json() == {"alerts": list(ALERT_SPECS)}


def test_new_preferences_are_saved_and_sent_back():
    store = Store()
    response = client_with(store).put("/v1/care/preferences", json=QUIET, headers=ASK)
    assert (response.status_code, response.json()) == (200, QUIET)
    assert response.headers["Cache-Control"] == "no-store"
    assert store.saved == CarePreferences(True, False, 30, frozenset({"blue_flag", "yellow_flag"}), 0, 90, True, False)


@pytest.mark.parametrize("headers", [{}, {"X-Kalmetra-Request": "change-settings"}], ids=["missing", "other"])
def test_only_a_request_that_says_so_changes_them(headers):
    store = Store()
    response = client_with(store, "pt-BR").put("/v1/care/preferences", json=QUIET, headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "care-change-not-asked"
    assert not response.json()["error"]["message"].startswith("care.")
    assert store.saved == CarePreferences()


@pytest.mark.parametrize(("body", "code"), [
    ({**QUIET, "volume": 101}, "care-invalid-volume"), ({**QUIET, "muted": ["horn"]}, "care-unknown-alert"),
    ({**QUIET, "car_alongside_repeat": 9}, "care-invalid-repeat"),
    ({**QUIET, "break_every": 5}, "care-invalid-break-interval"),
    ({**QUIET, "volume": "30"}, "invalid-request"), ({"volume": 30}, "invalid-request"),
])
def test_preferences_that_make_no_sense_are_refused_and_nothing_is_saved(body, code):
    store = Store()
    response = client_with(store).put("/v1/care/preferences", json=body, headers=ASK)
    assert (response.status_code, response.json()["error"]["code"]) == (422, code)
    assert not response.json()["error"]["message"].startswith("care.")
    assert store.saved == CarePreferences()


def test_preferences_that_cannot_be_written_are_told():
    store = Store()
    store.unavailable = True
    response = client_with(store).put("/v1/care/preferences", json=QUIET, headers=ASK)
    assert (response.status_code, response.json()["error"]["code"]) == (503, "care-preferences-unavailable")


def test_no_other_web_site_can_read_or_change_them():
    response = client_with(Store()).get("/v1/care/preferences", headers={"Origin": "https://example.com"})
    assert response.status_code == 403


def test_every_profile_can_be_listed_with_what_it_sets_and_nothing_of_the_rest():
    profiles = client_with(Store()).get("/v1/care/preferences/profiles").json()["profiles"]

    assert [profile["name"] for profile in profiles] == ["standard", "more_sound", "on_screen", "essentials"]
    assert profiles[2] == {"name": "on_screen", "sound": False, "muted": [], "car_alongside_repeat": 1.5,
                           "large_text": True, "read_out": True}


def test_a_body_that_is_not_json_is_told_as_the_body_not_as_a_place_in_it():
    response = client_with(Store()).put("/v1/care/preferences", content='{"enabled": tru',
                                    headers={"X-Kalmetra-Request": "change-care-preferences",
                                             "Content-Type": "application/json"})

    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Check these parameters: body."
