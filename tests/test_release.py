import json
import os
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]


def versions() -> dict[str, str]:
    package = json.loads((ROOT / "sdk" / "typescript" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "sdk" / "typescript" / "package-lock.json").read_text(encoding="utf-8"))
    return {
        "kalmetra": tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
        "kalmetra-dashboard": tomllib.loads(
            (ROOT / "dashboard" / "server" / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
        "kalmetra-sdk (Python)": tomllib.loads(
            (ROOT / "sdk" / "python" / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
        "kalmetra-sdk (npm)": package["version"],
        "kalmetra-sdk (npm lock)": lock["version"],
        "kalmetra-sdk (npm lock root)": lock["packages"][""]["version"],
    }


def test_the_packages_come_out_together_with_one_version():
    found = versions()

    assert len(set(found.values())) == 1, found
    assert re.fullmatch(r"\d+\.\d+\.\d+", found["kalmetra"])


def test_the_dashboard_installed_with_kalmetra_is_at_least_of_its_version():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    assert project["optional-dependencies"]["dashboard"] == [f"kalmetra-dashboard>={project['version']}"]


def test_a_release_tag_names_that_version():
    tag = os.environ.get("RELEASE_TAG")  # set by the release workflow

    assert tag is None or tag == f"v{versions()['kalmetra']}"


def test_the_npm_package_names_the_repository_that_publishes_it():
    package = json.loads((ROOT / "sdk" / "typescript" / "package.json").read_text(encoding="utf-8"))

    # npm checks this against the workflow that publishes with trusted publishing.
    assert package["repository"] == {"type": "git", "url": "git+https://github.com/norisilva/kalmetra.git",
                                     "directory": "sdk/typescript"}
