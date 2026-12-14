class KalmetraError(Exception):
    """Anything that kept the history from being read."""


class KalmetraUnavailable(KalmetraError):
    """The API could not be reached: `kalmetra api` is not running, or not at this address."""


class KalmetraApiError(KalmetraError):
    """The API answered with an error; `code` is stable, `message` is for people."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
