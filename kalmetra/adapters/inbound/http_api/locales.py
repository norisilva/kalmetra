from fastapi import APIRouter

from kalmetra.adapters.inbound.http_api.errors import ResourceNotFound
from kalmetra.adapters.inbound.http_api.schemas import Languages, Messages
from kalmetra.i18n.translator import LocaleCatalogs


def locales_router(locales: LocaleCatalogs) -> APIRouter:
    router = APIRouter(prefix="/v1/locales")

    @router.get("")
    def languages() -> Languages:
        return Languages(languages=list(locales.languages), default=locales.default_language)

    @router.get("/{language}")
    def messages(language: str) -> Messages:
        found = locales.messages(language)
        if found is None:
            raise ResourceNotFound("language-not-found")
        return Messages(language=language, messages=found)

    return router
