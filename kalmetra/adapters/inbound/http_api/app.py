from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from kalmetra.adapters.inbound.http_api.errors import ERROR_RESPONSES, ResourceNotFound
from kalmetra.adapters.inbound.http_api.schemas import API_VERSION, Info
from kalmetra.adapters.inbound.http_api.sessions import sessions_router
from kalmetra.application.ports import HistoryReader
from kalmetra.i18n.translator import Translator

LOCAL_HOST_NAMES = frozenset({"127.0.0.1", "localhost"})
_HTTP_ERROR_CODES = {404: "not-found", 405: "method-not-allowed"}


def create_app(history: HistoryReader, translate: Translator, version: str) -> FastAPI:
    # No /docs or /redoc: those pages load their scripts from the internet.
    app = FastAPI(title="Kalmetra", version=version, docs_url=None, redoc_url=None, responses=ERROR_RESPONSES,
                  redirect_slashes=False)

    def error(status: int, code: str, headers: dict[str, str] | None = None, **params: object) -> JSONResponse:
        message = translate(f"api.error.{code.replace('-', '_')}", **params)
        return JSONResponse({"error": {"code": code, "message": message}}, status, headers)

    @app.middleware("http")
    async def only_local_host_names(request: Request, call_next):
        # A web page can point its own host name at 127.0.0.1 to read local services through the browser.
        if request.url.hostname not in LOCAL_HOST_NAMES:
            return error(403, "invalid-host")
        return await call_next(request)

    @app.exception_handler(ResourceNotFound)
    async def resource_not_found(request: Request, problem: ResourceNotFound) -> JSONResponse:
        return error(404, problem.code)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, problem: RequestValidationError) -> JSONResponse:
        fields = sorted({str(detail["loc"][-1]) for detail in problem.errors()})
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
    return app
