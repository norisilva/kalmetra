import re
from dataclasses import dataclass

_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)(.*)")
_POST_RELEASE = re.compile(r"[-.]?post\d*")
_PRE_RELEASE = re.compile(r"[-.]?(a|alpha|b|beta|rc|c|dev|pre)[-.]?\d*|-[0-9A-Za-z.-]+")


@dataclass(frozen=True)
class Release:
    version: str
    page_url: str
    notes: str


@dataclass(frozen=True)
class UpdateCheck:
    current: str
    latest: Release | None
    upgrade_command: str | None  # None: this install has no command that updates it

    @property
    def newer(self) -> bool:
        return self.latest is not None and is_newer(self.latest.version, self.current)


def is_newer(candidate: str, current: str) -> bool:
    """Major.minor.patch: pre-release first, post-release after, `+local` ignored, unreadable never newer."""
    candidate_key, current_key = _order(candidate), _order(current)
    return candidate_key is not None and current_key is not None and candidate_key > current_key


def _order(version: str) -> tuple[int, int, int, int] | None:
    found = _VERSION.fullmatch(version.strip())
    if found is None:
        return None
    major, minor, patch, suffix = found.groups()
    suffix = suffix.split("+", 1)[0]
    if suffix == "":
        stage = 1
    elif _POST_RELEASE.fullmatch(suffix):
        stage = 2
    elif _PRE_RELEASE.fullmatch(suffix):
        stage = 0
    else:
        return None
    return int(major), int(minor), int(patch), stage
