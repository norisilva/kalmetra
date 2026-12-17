from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from kalmetra.adapters.inbound.http_api.errors import ERROR_RESPONSES, ApiProblem, problem_of
from kalmetra.adapters.inbound.http_api.locales import locales_router
from kalmetra.adapters.inbound.http_api.recordings import recordings_router
from kalmetra.adapters.inbound.http_api.schemas import API_VERSION, Info
from kalmetra.adapters.inbound.http_api.sessions import sessions_router
from kalmetra.adapters.inbound.http_api.settings import settings_router
from kalmetra.adapters.inbound.http_api.updates import updates_router
from kalmetra.application.ports import HistoryReader, RecordingsFolder, SettingsStore
from kalmetra.application.updates import UpdateChecker
from kalmetra.domain.settings import GameProfile
from kalmetra.i18n.translator import LocaleCatalogs, Translator

LOCAL_HOST_NAMES = frozenset({"127.0.0.1", "localhost"})
_HTTP_ERROR_CODES = {404: "not-found", 405: "method-not-allowed"}


@dataclass(frozen=True)
class SharedReading:
    """The pages of other addresses that the user allows, and the paths they may read."""

    origins: frozenset[str] = frozenset()
    paths: tuple[str, ...] = ()

    def allows(self, origin: str, method: str, path: str) -> bool:
        return origin in self.origins and method == "GET" and any(
            path == shared or path.startswith(shared + "/") for shared in self.paths)


def _origin_host(origin: str) -> str | None:
    try:
        return urlsplit(origin).hostname
    except ValueError:
        return None


def create_app(history: HistoryReader, translate: Translator, version: str, locales: LocaleCatalogs,
               updates: UpdateChecker, settings: SettingsStore,
               game: GameProfile, folder: RecordingsFolder,
               modules: Mapping[str, Callable[[Callable[[int, str], Exception]], APIRouter]] | None = None,
               shared: SharedReading = SharedReading()) -> FastAPI:
    """Each module makes its routes, given how to make an error that this API answers with."""
    # No /docs or /redoc: those pages load their scripts from the internet.
    app = FastAPI(title="Kalmetra", version=version, docs_url=None, redoc_url=None, responses=ERROR_RESPONSES,
                  redirect_slashes=False)

    def error(status: int, code: str, headers: dict[str, str] | None = None, **params: object) -> JSONResponse:
        message = translate(f"api.error.{code.replace('-', '_')}", **params)
        return JSONResponse({"error": {"code": code, "message": message}}, status, headers)

    @app.middleware("http")
    async def only_local_callers(request: Request, call_next):
        # A web page can point its own host name at 127.0.0.1 to read local services through the browser.
        if request.url.hostname not in LOCAL_HOST_NAMES:
            return error(403, "invalid-host")
        origin = request.headers.get("origin")
        allowed = origin is not None and shared.allows(origin, request.method, request.url.path)
        if origin is not None and not allowed and _origin_host(origin) not in LOCAL_HOST_NAMES:
            return error(403, "invalid-origin")
        response = await call_next(request)
        if allowed:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(ApiProblem)
    async def api_problem(request: Request, problem: ApiProblem) -> JSONResponse:
        message = translate(problem.message_key)
        return JSONResponse({"error": {"code": problem.code, "message": message}}, problem.status)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, problem: RequestValidationError) -> JSONResponse:
        # A number is a place in a list, or in a body that is not JSON: what holds it has the name.
        fields = sorted({[part for part in detail["loc"] if isinstance(part, str)][-1] for detail in problem.errors()})
        return error(422, "invalid-request", fields=", ".join(fields))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, problem: HTTPException) -> JSONResponse:
        return error(problem.status_code, _HTTP_ERROR_CODES.get(problem.status_code, "http-error"), problem.headers)

    @app.exception_handler(Exception)
    async def internal_error(request: Request, problem: Exception) -> JSONResponse:
        return error(500, "internal-error")  # the server logs the cause itself

    @app.get("/v1/info")
    def info() -> Info:
        return Info(name="kalmetra", version=version, api_version=API_VERSION)

    app.include_router(sessions_router(history))
    app.include_router(locales_router(locales))
    app.include_router(updates_router(updates))
    app.include_router(settings_router(settings, game))
    app.include_router(recordings_router(folder))
    for module, router_of in (modules or {}).items():
        app.include_router(router_of(problem_of(module)))
    return app
