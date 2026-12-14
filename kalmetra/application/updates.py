from kalmetra.application.ports import ReleaseSource
from kalmetra.domain.updates import UpdateCheck


class UpdateChecker:
    """Asks for the latest release only when a check is made: nothing leaves this computer otherwise."""

    def __init__(self, current: str, releases: ReleaseSource, upgrade_command: str | None) -> None:
        self._current = current
        self._releases = releases
        self._upgrade_command = upgrade_command

    def check(self) -> UpdateCheck:
        return UpdateCheck(self._current, self._releases.latest(), self._upgrade_command)
