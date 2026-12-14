import pytest

from kalmetra.domain.updates import Release, UpdateCheck, is_newer

RELEASE = Release("1.1.0", "https://github.com/norisilva/kalmetra/releases/tag/v1.1.0", "Faster index.")


@pytest.mark.parametrize(("candidate", "current"), [
    ("1.0.1", "1.0.0"), ("1.1.0", "1.0.9"), ("2.0.0", "1.9.9"), ("v1.10.0", "1.9.0"), ("1.0.0", "1.0.0rc1"),
    ("1.0.0", "0.1.0"), ("1.0.0", "1.0.0-rc.1"), ("1.0.0", "1.0.0.dev3"), ("1.0.0", "1.0.0b2"),
    ("1.0.1", "1.0.0+local"), ("1.0.1", "1.0.0.post1"),
])
def test_a_higher_version_is_newer(candidate, current):
    assert is_newer(candidate, current)


@pytest.mark.parametrize(("candidate", "current"), [
    ("1.0.0", "1.0.0"), ("v1.0.0", "1.0.0"), ("0.9.0", "1.0.0"), ("1.0.0rc1", "1.0.0"), ("1.9.0", "1.10.0"),
    ("nightly", "1.0.0"), ("1.0", "0.1.0"), ("", "1.0.0"), ("1.0.0", "1.0.0.post1"), ("1.0.0", "1.0.0+local"),
    ("1.0.0+local", "1.0.0"), ("1.0.1junk", "1.0.0"),
])
def test_an_equal_lower_or_unreadable_version_is_not_newer(candidate, current):
    assert not is_newer(candidate, current)


def test_a_check_tells_whether_the_latest_release_is_newer():
    assert UpdateCheck("1.0.0", RELEASE, "pip install -U kalmetra").newer
    assert not UpdateCheck("1.1.0", RELEASE, "pip install -U kalmetra").newer
    assert not UpdateCheck("1.0.0", None, "pip install -U kalmetra").newer
