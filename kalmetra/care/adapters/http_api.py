from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Header, Response
from pydantic import BaseModel, ConfigDict

from kalmetra.care.adapters.live.live_care_api import LiveCareApi
from kalmetra.care.application.alert_rules import ALERT_SPECS
from kalmetra.care.application.ports import PreferencesDamaged, PreferencesUnavailable, PreferenceStore
from kalmetra.care.application.profiles import FACTORY, PROFILES
from kalmetra.care.domain.preferences import CarePreferences, InvalidPreferences

ASKED = "change-care-preferences"


class Preferences(BaseModel):
    model_config = ConfigDict(strict=True)

    enabled: bool
    sound: bool
    volume: int
    muted: list[str]
    car_alongside_repeat: float
    break_every: int
    large_text: bool
    read_out: bool

    @classmethod
    def of(cls, preferences: CarePreferences) -> "Preferences":
        return cls(enabled=preferences.enabled, sound=preferences.sound, volume=preferences.volume,
                   muted=_known(preferences.muted), car_alongside_repeat=preferences.car_alongside_repeat,
                   break_every=preferences.break_every, large_text=preferences.large_text,
                   read_out=preferences.read_out)


class AlertNames(BaseModel):
    alerts: list[str]


class Profile(BaseModel):
    """What choosing it sets. The rest of the preferences stays as it is."""

    name: str
    sound: bool
    muted: list[str]
    car_alongside_repeat: float
    large_text: bool
    read_out: bool


class Profiles(BaseModel):
    profiles: list[Profile]


def _known(alerts: frozenset[str]) -> list[str]:
    return sorted(alerts & ALERT_SPECS.keys())  # another version may have had others


def care_router(store: PreferenceStore, refuse: Callable[[int, str], Exception], live: LiveCareApi) -> APIRouter:
    """`refuse(status, code)` makes the error the API answers with."""
    router = APIRouter(prefix="/v1/care")
    router.include_router(live.router())

    @router.get("/preferences")
    def read() -> Preferences:
        try:
            return Preferences.of(store.load() or FACTORY)
        except PreferencesDamaged:
            return Preferences.of(FACTORY)  # what plays now; saving repairs the file
        except PreferencesUnavailable:
            raise refuse(503, "preferences-unavailable") from None

    @router.get("/preferences/alerts")
    def alerts() -> AlertNames:
        """Every alert that can be muted, the most urgent first."""
        return AlertNames(alerts=list(ALERT_SPECS))

    @router.get("/preferences/profiles")
    def profiles() -> Profiles:
        """Ready-made preferences. The texts `care.profile.{name}` and `care.profile.{name}.about` tell of each."""
        return Profiles(profiles=[
            Profile(name=name, sound=chosen.sound, muted=_known(chosen.muted),
                    car_alongside_repeat=chosen.car_alongside_repeat, large_text=chosen.large_text,
                    read_out=chosen.read_out)
            for name, chosen in PROFILES.items()])

    @router.put("/preferences")
    def change(changed: Preferences, response: Response,
               x_kalmetra_request: Annotated[str | None, Header()] = None) -> Preferences:
        # A web page cannot send that header here without a CORS preflight, which this API refuses.
        if x_kalmetra_request != ASKED:
            raise refuse(403, "change-not-asked")
        if not ALERT_SPECS.keys() >= set(changed.muted):
            raise refuse(422, "unknown-alert")
        try:
            preferences = CarePreferences(**{**changed.model_dump(), "muted": frozenset(changed.muted)})
            store.save(preferences)
        except InvalidPreferences as refused:
            raise refuse(422, refused.code) from None
        except PreferencesUnavailable:
            raise refuse(503, "preferences-unavailable") from None
        response.headers["Cache-Control"] = "no-store"
        return Preferences.of(preferences)

    return router
