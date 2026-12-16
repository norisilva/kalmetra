import dataclasses
import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlencode

from kalmetra_sdk import live
from kalmetra_sdk.errors import KalmetraApiError, KalmetraError, KalmetraUnavailable
from kalmetra_sdk.models import (
    AlertBoard,
    AlertStats,
    Info,
    Json,
    FolderPath,
    KalmetraGame,
    KalmetraSettings,
    Lap,
    Languages,
    Session,
    SessionList,
    SessionWithCars,
    Signals,
    Update,
)

DEFAULT_URL = "http://127.0.0.1:8720"
MAX_PAGE = 500


class KalmetraClient:
    """Reads the session history from a running `kalmetra api`."""

    def __init__(self, base_url: str = DEFAULT_URL, timeout: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # the API is local: no proxy

    def info(self) -> Info:
        return Info.from_json(self._request("/v1/info"))

    def sessions(self, *, game: str | None = None, category: str | None = None, session_type: str | None = None,
                 track: str | None = None, online: bool | None = None, finished: bool | None = None,
                 since: datetime | None = None, until: datetime | None = None,
                 limit: int = 50, offset: int = 0) -> SessionList:
        """One page, newest first. A time without a zone is local time."""
        query = {"game": game, "category": category, "session_type": session_type, "track": track, "online": online,
                 "finished": finished, "since": since, "until": until, "limit": limit, "offset": offset}
        return SessionList.from_json(self._request("/v1/sessions", query))

    def all_sessions(self, *, page_size: int = MAX_PAGE, game: str | None = None, category: str | None = None,
                     session_type: str | None = None, track: str | None = None, online: bool | None = None,
                     finished: bool | None = None, since: datetime | None = None,
                     until: datetime | None = None) -> Iterator[Session]:
        """Every session that matches, newest first, asking for one page at a time.

        A session recorded meanwhile pushes the others a place down; each one still comes once.
        """
        filters = {"game": game, "category": category, "session_type": session_type, "track": track,
                   "online": online, "finished": finished, "since": since, "until": until}
        seen: set[str] = set()
        offset = 0
        while True:
            page = self.sessions(**filters, limit=page_size, offset=offset)
            yield from (session for session in page.sessions if session.id not in seen)
            seen.update(session.id for session in page.sessions)
            offset += len(page.sessions)
            if not page.sessions or offset >= page.total:
                return

    def session(self, session_id: str) -> SessionWithCars:
        return SessionWithCars.from_json(self._request(f"/v1/sessions/{quote(session_id, safe='')}"))

    def laps(self, session_id: str, car: int | None = None) -> list[Lap]:
        data = self._request(f"/v1/sessions/{quote(session_id, safe='')}/laps", {"car": car})
        return [Lap.from_json(item) for item in data["laps"]]

    def languages(self) -> Languages:
        return Languages.from_json(self._request("/v1/locales"))

    def messages(self, language: str) -> dict[str, str]:
        return dict(self._request(f"/v1/locales/{quote(language, safe='')}")["messages"])

    def check_update(self) -> Update:
        """Has `kalmetra api` ask the Kalmetra releases page on GitHub for a newer version."""
        return Update.from_json(self._request("/v1/update", headers={"X-Kalmetra-Request": "check-update"}))

    def settings(self) -> KalmetraSettings:
        return KalmetraSettings.from_json(self._request("/v1/settings"))

    def recordings_folder(self) -> FolderPath:
        return FolderPath.from_json(self._request("/v1/recordings/folder"))

    def open_recordings_folder(self) -> FolderPath:
        """Shows the recordings folder in the file manager of the computer running Kalmetra."""
        headers = {"X-Kalmetra-Request": "open-folder"}
        return FolderPath.from_json(self._request("/v1/recordings/folder/open", headers=headers, method="POST"))

    def recorded_game(self) -> KalmetraGame:
        """The game Kalmetra records, its usual port and whether Kalmetra can set it up."""
        return KalmetraGame.from_json(self._request("/v1/settings/game"))

    def change_settings(self, settings: KalmetraSettings) -> KalmetraSettings:
        """Saves Kalmetra's settings; a new port or forwarding applies the next time Kalmetra opens."""
        body = json.dumps(dataclasses.asdict(settings)).encode()
        headers = {"X-Kalmetra-Request": "change-settings", "Content-Type": "application/json"}
        return KalmetraSettings.from_json(self._request("/v1/settings", headers=headers, method="PUT", body=body))

    def alerts(self) -> AlertBoard:
        """The alerts of Kalmetra Care showing now."""
        return AlertBoard.from_json(self._request("/v1/care/alerts"))

    def follow_alerts(self, *, retry_after: float = 2.5) -> Generator[AlertBoard, None, None]:
        """The alerts showing now and again on each change, without end.

        It waits for each change, so give it a thread of its own in a program that does anything else. When the
        connection drops it gives one board with the state `lost` and tries again every `retry_after` seconds.
        """
        return live.follow(lambda: self._stream("/v1/care/alerts/stream"), AlertBoard.from_json, live.LOST_ALERTS,
                           retry_after)

    def alert_stats(self) -> AlertStats:
        """What became of the sounds of the alerts in the recording that is open."""
        return AlertStats.from_json(self._request("/v1/care/alerts/stats"))

    def signals(self) -> Signals:
        """What the game shows the driver now, before any rule of the alerts."""
        return Signals.from_json(self._request("/v1/care/signals"))

    def follow_signals(self, *, retry_after: float = 2.5) -> Generator[Signals, None, None]:
        """What the game shows the driver now and again on each change, without end, as `follow_alerts` does."""
        return live.follow(lambda: self._stream("/v1/care/signals/stream"), Signals.from_json, live.LOST_SIGNALS,
                           retry_after)

    @contextmanager
    def _stream(self, path: str) -> Iterator[http.client.HTTPResponse]:
        request = urllib.request.Request(self._base_url + path, headers={"Accept": "text/event-stream"})
        with self._reaching(), self._opener.open(request, timeout=live.SILENCE) as response:
            yield response

    def _request(self, path: str, query: dict[str, Any] | None = None, headers: dict[str, str] | None = None,
             method: str = "GET", body: bytes | None = None) -> Json:
        url = self._base_url + path
        parameters = {name: _text(value) for name, value in (query or {}).items() if value is not None}
        if parameters:
            url += "?" + urlencode(parameters)
        request = urllib.request.Request(url, data=body, method=method,
                                         headers={"Accept": "application/json", **(headers or {})})
        with self._reaching(), self._opener.open(request, timeout=self._timeout) as response:
            return json.load(response)

    @contextmanager
    def _reaching(self) -> Iterator[None]:
        try:
            yield
        except urllib.error.HTTPError as failure:
            raise _api_error(failure) from None
        except (OSError, http.client.HTTPException, ValueError) as failure:
            raise KalmetraUnavailable(f"no Kalmetra API at {self._base_url}: {failure!r}") from failure


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.astimezone().isoformat()
    return str(value)


def _api_error(failure: urllib.error.HTTPError) -> KalmetraError:
    with failure:
        try:
            error = json.load(failure)["error"]
            if error["code"] == "api-unavailable":  # the dashboard program answers when the API behind it is down
                return KalmetraUnavailable("the Kalmetra API behind this address is not running")
            return KalmetraApiError(failure.code, error["code"], error.get("message", ""))
        except (ValueError, KeyError, TypeError, OSError, http.client.HTTPException):
            return KalmetraApiError(failure.code, "http-error", failure.reason or "")
