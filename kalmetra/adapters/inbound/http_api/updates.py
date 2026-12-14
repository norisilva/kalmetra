from typing import Annotated

from fastapi import APIRouter, Header, Response

from kalmetra.adapters.inbound.http_api.errors import ApiProblem
from kalmetra.adapters.inbound.http_api.schemas import Update
from kalmetra.application.ports import ReleaseSourceUnavailable
from kalmetra.application.updates import UpdateChecker

ASKED = "check-update"


def updates_router(checker: UpdateChecker) -> APIRouter:
    router = APIRouter(prefix="/v1/update")

    @router.get("")
    def check(response: Response, x_kalmetra_request: Annotated[str | None, Header()] = None) -> Update:
        """Asks the Kalmetra releases page on GitHub, only for a request that carries the header."""
        # A web page cannot send that header here without a CORS preflight, which this API refuses.
        if x_kalmetra_request != ASKED:
            raise ApiProblem(403, "update-check-not-asked")
        try:
            found = checker.check()
        except ReleaseSourceUnavailable:
            raise ApiProblem(503, "update-source-unavailable") from None
        response.headers["Cache-Control"] = "no-store"
        return Update.of(found)

    return router
