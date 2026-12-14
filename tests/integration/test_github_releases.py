import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from kalmetra.adapters.outbound.github.releases import DEFAULT_TIMEOUT, GitHubReleases
from kalmetra.application.ports import ReleaseSourceUnavailable
from kalmetra.domain.updates import Release

PAGE = "https://github.com/norisilva/kalmetra/releases/tag/v1.1.0"


@contextmanager
def fake_github(status: int, body: bytes) -> Iterator[tuple[str, list]]:
    asked: list = []

    class Answer(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append((self.path, dict(self.headers)))
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Answer) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}", asked
        finally:
            server.shutdown()
            thread.join(5)


def releases(api_url: str) -> GitHubReleases:
    return GitHubReleases("norisilva/kalmetra", "kalmetra/1.0.0", api_url=api_url, timeout=2)


def latest_json(**fields) -> bytes:
    return json.dumps({"tag_name": "v1.1.0", "html_url": PAGE, "body": "Faster index.", **fields}).encode()


def test_the_latest_release_is_read_from_the_project_releases():
    with fake_github(200, latest_json()) as (url, asked):
        latest = releases(url).latest()

    assert latest == Release("1.1.0", PAGE, "Faster index.")
    [(path, headers)] = asked
    assert path == "/repos/norisilva/kalmetra/releases/latest"
    assert headers["User-Agent"] == "kalmetra/1.0.0"
    assert headers["Accept"] == "application/vnd.github+json"
    assert not {"Cookie", "Authorization"} & set(headers)


def test_a_release_without_notes_has_empty_notes():
    with fake_github(200, latest_json(body=None)) as (url, _):
        assert releases(url).latest().notes == ""


@pytest.mark.parametrize("page", ["javascript:alert(1)", "https://example.com/norisilva/kalmetra/releases/x",
                                  "https://github.com/someone/else/releases/tag/v1.1.0",
                                  "https://github.com/norisilva/kalmetra-fake/releases"])
def test_a_page_outside_the_project_releases_is_replaced_by_the_releases_page(page):
    with fake_github(200, latest_json(html_url=page)) as (url, _):
        assert releases(url).latest().page_url == "https://github.com/norisilva/kalmetra/releases"


def test_a_project_with_no_release_has_none():
    with fake_github(404, b'{"message": "Not Found"}') as (url, _):
        assert releases(url).latest() is None


@pytest.mark.parametrize(("status", "body"), [(403, b'{"message": "API rate limit exceeded"}'), (500, b"oops"),
                                              (200, b"<html>"), (200, b'{"name": "no tag"}'), (200, b"[]")])
def test_an_answer_that_cannot_be_used_is_told_apart(status, body):
    with fake_github(status, body) as (url, _), pytest.raises(ReleaseSourceUnavailable):
        releases(url).latest()


def test_a_refusal_is_told_by_its_status_alone():
    with fake_github(403, b'{"message": "API rate limit exceeded"}') as (url, _), \
            pytest.raises(ReleaseSourceUnavailable, match="^HTTP 403$"):
        releases(url).latest()


def test_github_is_given_up_on_before_the_kits_give_up_on_kalmetra():
    assert DEFAULT_TIMEOUT < 10


def test_nothing_answering_is_told_apart():
    with fake_github(200, b"") as (url, _):
        pass

    with pytest.raises(ReleaseSourceUnavailable):
        releases(url).latest()
