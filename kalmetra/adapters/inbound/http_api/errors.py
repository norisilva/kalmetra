from collections.abc import Callable

from kalmetra.adapters.inbound.http_api.schemas import Error

# Fixed here: FastAPI would take them from the running Python, which renamed 422 in 3.13.
_STATUS_LABELS = {403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed", 422: "Unprocessable Content",
                  500: "Internal Server Error", 503: "Service Unavailable"}
ERROR_RESPONSES = {status: {"model": Error, "description": label} for status, label in _STATUS_LABELS.items()}


class ApiProblem(Exception):
    """Answered with this status and code; the message comes from the locale files."""

    def __init__(self, status: int, code: str, message_key: str | None = None) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message_key = message_key or f"api.error.{code.replace('-', '_')}"


def problem_of(module: str) -> Callable[[int, str], ApiProblem]:
    """Makes the errors of a module, whose codes and messages carry its name."""
    return lambda status, code: ApiProblem(status, f"{module}-{code}", f"{module}.error.{code.replace('-', '_')}")


class ResourceNotFound(ApiProblem):
    def __init__(self, code: str) -> None:
        super().__init__(404, code)
