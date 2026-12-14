from kalmetra.application.updates import UpdateChecker
from kalmetra.domain.updates import Release, UpdateCheck
from tests.fakes import FakeReleases

RELEASE = Release("1.1.0", "https://github.com/norisilva/kalmetra/releases/tag/v1.1.0", "Faster index.")


def test_the_source_is_asked_only_when_a_check_is_made():
    releases = FakeReleases(RELEASE)
    checker = UpdateChecker("1.0.0", releases, "pip install -U kalmetra")

    assert releases.asked == 0
    assert checker.check() == UpdateCheck("1.0.0", RELEASE, "pip install -U kalmetra")
    assert releases.asked == 1


def test_a_project_with_no_release_yet_has_no_update():
    assert UpdateChecker("1.0.0", FakeReleases(None), "pip install -U kalmetra").check().latest is None
