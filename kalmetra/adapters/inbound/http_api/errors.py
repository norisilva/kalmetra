from kalmetra.adapters.inbound.http_api.schemas import Error

ERROR_RESPONSES = {status: {"model": Error} for status in (403, 404, 405, 422, 500)}


class ResourceNotFound(Exception):
    """Answered as 404 with this code; the message comes from the locale files."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
