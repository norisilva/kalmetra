from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Header, Response
from pydantic import BaseModel, ConfigDict

from kalmetra.care.adapters.live.live_alerts_api import LiveAlertsApi
from kalmetra.care.application.alert_rules import ALERT_SPECS
from kalmetra.care.application.ports import PreferencesDamaged, PreferencesUnavailable, PreferenceStore
from kalmetra.care.domain.preferences import CarePreferences, InvalidPreferences

ASKED = "change-care-preferences"


class Preferences(BaseModel):
    model_config = ConfigDict(strict=True)

    enabled: bool
    sound: bool
    volume: int
    muted: list[str]

    @classmethod
    def of(cls, preferences: CarePreferences) -> "Preferences":
        return cls(enabled=preferences.enabled, sound=preferences.sound, volume=preferences.volume,
                   muted=sorted(preferences.muted & ALERT_SPECS.keys()))  # another version may have had others


class AlertNames(BaseModel):
    alerts: list[str]


def care_router(store: PreferenceStore, refuse: Callable[[int, str], Exception], live: LiveAlertsApi) -> APIRouter:
    """`refuse(status, code)` makes the error the API answers with."""
    router = APIRouter(prefix="/v1/care")
    router.include_router(live.router())

    @router.get("/preferences")
    def read() -> Preferences:
        try:
            return Preferences.of(store.load() or CarePreferences())
        except PreferencesDamaged:
            return Preferences.of(CarePreferences())  # what plays now; saving repairs the file
        except PreferencesUnavailable:
            raise refuse(503, "preferences-unavailable") from None

    @router.get("/preferences/alerts")
    def alerts() -> AlertNames:
        """Every alert that can be muted, the most urgent first."""
        return AlertNames(alerts=list(ALERT_SPECS))

    @router.put("/preferences")
    def change(changed: Preferences, response: Response,
               x_kalmetra_request: Annotated[str | None, Header()] = None) -> Preferences:
        # A web page cannot send that header here without a CORS preflight, which this API refuses.
        if x_kalmetra_request != ASKED:
            raise refuse(403, "change-not-asked")
        if not ALERT_SPECS.keys() >= set(changed.muted):
            raise refuse(422, "unknown-alert")
        try:
            preferences = CarePreferences(changed.enabled, changed.sound, changed.volume, frozenset(changed.muted))
            store.save(preferences)
        except InvalidPreferences as refused:
            raise refuse(422, refused.code) from None
        except PreferencesUnavailable:
            raise refuse(503, "preferences-unavailable") from None
        response.headers["Cache-Control"] = "no-store"
        return Preferences.of(preferences)

    return router
