from typing import Annotated

from fastapi import APIRouter, Header, Response

from kalmetra.adapters.inbound.http_api.errors import ApiProblem
from kalmetra.adapters.inbound.http_api.schemas import KalmetraGame, KalmetraSettings
from kalmetra.application.ports import SettingsStore
from kalmetra.domain.settings import GameProfile, InvalidSettings

ASKED = "change-settings"


def settings_router(store: SettingsStore, game: GameProfile) -> APIRouter:
    router = APIRouter(prefix="/v1/settings")

    @router.get("/game")
    def recorded_game() -> KalmetraGame:
        return KalmetraGame.of(game)

    @router.get("")
    def read() -> KalmetraSettings:
        return KalmetraSettings.of(store.load())

    @router.put("")
    def change(changed: KalmetraSettings, response: Response,
               x_kalmetra_request: Annotated[str | None, Header()] = None) -> KalmetraSettings:
        """The only change this API makes: Kalmetra's own settings, never the history."""
        # A web page cannot send that header here without a CORS preflight, which this API refuses.
        if x_kalmetra_request != ASKED:
            raise ApiProblem(403, "settings-change-not-asked")
        try:
            settings = changed.to_settings()
        except InvalidSettings as refused:
            raise ApiProblem(422, f"settings-{refused.code}") from None
        store.save(settings)
        response.headers["Cache-Control"] = "no-store"
        return KalmetraSettings.of(settings)

    return router
