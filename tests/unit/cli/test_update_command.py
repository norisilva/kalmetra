import subprocess
import sys

import pytest

import kalmetra.adapters.outbound.github.releases
import kalmetra.main
from kalmetra.adapters.inbound.cli.arguments import UpdateOptions, parse_command
from kalmetra.adapters.inbound.cli.console_reporter import ConsoleReporter
from kalmetra.application.ports import ReleaseSourceUnavailable
from kalmetra.application.updates import UpdateChecker
from kalmetra.domain.updates import Release
from kalmetra.i18n.translator import load_translator
from kalmetra.main import LOCALE_PACKAGES, update, upgrade_command
from tests.fakes import FakeReleases

UPGRADE_COMMAND = "python -m pip install --upgrade kalmetra"
PAGE = "https://github.com/norisilva/kalmetra/releases/tag/v1.1.0"


def run_update(releases: FakeReleases, current: str = "1.0.0", language: str = "en") -> tuple[int, list[str]]:
    lines: list[str] = []
    reporter = ConsoleReporter(load_translator(language, LOCALE_PACKAGES), lines.append)
    return update(reporter, UpdateChecker(current, releases, UPGRADE_COMMAND)), lines


def test_the_update_command_takes_no_options():
    assert parse_command(["update"], load_translator("en"), ["f1_25"]) == UpdateOptions()


def test_a_newer_version_is_told_with_what_is_new_its_page_and_how_to_update():
    exit_code, lines = run_update(FakeReleases(Release("1.1.0", PAGE, "Faster index.\n\n- Fixes.")))

    assert exit_code == 0
    assert lines == [f"Kalmetra 1.1.0 is out (this one is 1.0.0): {PAGE}",
                     "What is new:\nFaster index.\n\n- Fixes.",
                     "To update, close every Kalmetra window and run: python -m pip install --upgrade kalmetra"]


def test_release_notes_cannot_steer_the_terminal():
    notes = "\x1b[2J\x1b]0;title\x07Faster\r\n\tindex.\x00\x9b2J\u202eevil\u2066"
    _, lines = run_update(FakeReleases(Release("1.1.0", PAGE, notes)))

    assert lines[1] == "What is new:\n[2J]0;titleFaster\n\tindex.2Jevil"


def test_a_release_without_notes_says_nothing_about_them():
    _, lines = run_update(FakeReleases(Release("1.1.0", PAGE, "")))

    assert len(lines) == 2


@pytest.mark.parametrize("latest", [Release("1.0.0", PAGE, ""), None], ids=["same", "none-released"])
def test_the_newest_version_is_told_so(latest):
    assert run_update(FakeReleases(latest)) == (0, ["Kalmetra 1.0.0 is the newest version."])


def test_a_check_that_cannot_be_made_is_told_and_fails():
    exit_code, lines = run_update(FakeReleases(failure=ReleaseSourceUnavailable("GitHub answered 403")))

    assert exit_code == 1
    assert lines == ["Could not check for a new version: GitHub answered 403. Try again later."]


def test_the_check_speaks_the_users_language():
    _, lines = run_update(FakeReleases(Release("1.1.0", PAGE, "")), language="pt-BR")

    assert lines[0] == f"Saiu o Kalmetra 1.1.0 (este é o 1.0.0): {PAGE}"


def test_the_command_asks_the_kalmetra_releases_page(monkeypatch, capsys):
    asked: list[tuple] = []

    class Releases(FakeReleases):
        def __init__(self, repository: str, user_agent: str) -> None:
            asked.append((repository, user_agent))
            super().__init__(None)

    monkeypatch.setattr(kalmetra.adapters.outbound.github.releases, "GitHubReleases", Releases)
    monkeypatch.setattr(kalmetra.main, "version", lambda name: "1.0.0")

    assert kalmetra.main.main(["--lang", "en", "update"]) == 0
    assert asked == [("norisilva/kalmetra", "kalmetra/1.0.0")]
    assert capsys.readouterr().out == "Kalmetra 1.0.0 is the newest version.\n"


def test_the_recorder_does_not_load_what_the_update_check_needs():
    # Measured: urllib.request and http.client add about 35 ms to every start of the recorder.
    loaded = subprocess.run([sys.executable, "-c", "import sys, kalmetra.main; print('urllib.request' in sys.modules)"],
                            capture_output=True, text=True, check=True).stdout.strip()

    assert loaded == "False"


def test_the_portable_program_is_updated_by_downloading_the_new_one():
    lines: list[str] = []
    reporter = ConsoleReporter(load_translator("en", LOCALE_PACKAGES), lines.append)

    update(reporter, UpdateChecker("1.0.0", FakeReleases(Release("1.1.0", PAGE, "")), None))

    assert lines[-1] == ("To update, close Kalmetra, download the new Kalmetra.exe from the release page "
                         "and use it in place of the old one.")


@pytest.mark.parametrize(("installed", "package"), [
    ((), "kalmetra"),
    (("kalmetra_dashboard",), '"kalmetra[dashboard]"'),
    (("kalmetra_dashboard", "sounddevice"), '"kalmetra[dashboard,care]"'),
])
def test_the_command_to_update_keeps_the_optional_parts_installed(monkeypatch, installed, package):
    monkeypatch.setattr(kalmetra.main.importlib.util, "find_spec", lambda name: name if name in installed else None)

    assert upgrade_command() == f"python -m pip install --upgrade {package}"


def test_the_portable_program_has_no_command_to_update(monkeypatch):
    monkeypatch.setattr(kalmetra.main.sys, "frozen", True, raising=False)

    assert upgrade_command() is None
