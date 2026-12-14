import http.client
import json
import urllib.error
import urllib.request
from typing import Any

from kalmetra.application.ports import ReleaseSourceUnavailable
from kalmetra.domain.updates import Release

_MOST_READ = 1_000_000  # a release answer is a few kB; more than this is not GitHub
# Well under the kits' 10 s, so a program asking through `kalmetra api` hears its 503 instead of giving up first.
DEFAULT_TIMEOUT = 4.0


class GitHubReleases:
    """The latest release on a project's releases page. Sends nothing but the request itself."""

    def __init__(self, repository: str, user_agent: str, api_url: str = "https://api.github.com",
                 timeout: float = DEFAULT_TIMEOUT) -> None:
        self._repository = repository
        self._user_agent = user_agent
        self._api_url = api_url.rstrip("/")
        self._timeout = timeout

    def latest(self) -> Release | None:
        request = urllib.request.Request(f"{self._api_url}/repos/{self._repository}/releases/latest", headers={
            "Accept": "application/vnd.github+json", "User-Agent": self._user_agent})
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                return self._release(json.loads(response.read(_MOST_READ)))
        except urllib.error.HTTPError as failure:
            failure.close()
            if failure.code == 404:
                return None
            raise ReleaseSourceUnavailable(f"HTTP {failure.code}") from None
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as failure:
            raise ReleaseSourceUnavailable(str(failure) or type(failure).__name__) from failure

    def _release(self, data: Any) -> Release:
        if not isinstance(data, dict):
            raise ValueError("not a release")
        releases_page = f"https://github.com/{self._repository}/releases"
        page = data.get("html_url")
        if not (isinstance(page, str) and page.startswith(releases_page + "/")):
            page = releases_page
        return Release(str(data["tag_name"]).removeprefix("v"), page, data.get("body") or "")
