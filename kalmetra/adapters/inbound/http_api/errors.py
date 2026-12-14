from kalmetra.adapters.inbound.http_api.schemas import Error

ERROR_RESPONSES = {status: {"model": Error} for status in (403, 404, 405, 422, 500, 503)}


class ApiProblem(Exception):
    """Answered with this status and code; the message comes from the locale files."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


class ResourceNotFound(ApiProblem):
    def __init__(self, code: str) -> None:
        super().__init__(404, code)
