import shutil
import sys
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path

_LEFTOVER_SUFFIX = ".kalmetra-leftover"
_PACKAGED_PREFIX = "_PYI_"
_RESET = "PYINSTALLER_RESET_ENVIRONMENT"


@dataclass(frozen=True)
class PackagedEnvironment:
    """The variables that let Kalmetra's own helpers reuse what the one-file program already unpacked."""

    variables: dict[str, str]

    @classmethod
    def take_from(cls, environment: MutableMapping[str, str]) -> "PackagedEnvironment":
        # Out of the process environment: a browser started from here would pass them to a Kalmetra.exe opened from
        # it, which would then run the old version's unpacked files.
        variables = {name: environment.pop(name) for name in [name for name in environment
                                                              if name.startswith(_PACKAGED_PREFIX)]}
        if variables:
            environment[_RESET] = "1"
        return cls(variables)

    def for_helpers(self, environment: Mapping[str, str]) -> dict[str, str]:
        if not self.variables:
            return dict(environment)
        return {**{name: value for name, value in environment.items() if name != _RESET}, **self.variables}


def unpacked_program() -> Path | None:
    """Where the one-file Windows program unpacked itself for this run; None when run from Python."""
    folder = getattr(sys, "_MEIPASS", None)
    return Path(folder) if getattr(sys, "frozen", False) and folder else None


def remove_leftover_unpacks(own: Path) -> list[Path]:
    """Removes what earlier runs left unpacked when Windows ended them before they could clean up."""
    removed = []
    for folder in own.parent.glob("_MEI*"):
        if folder == own or not folder.is_dir():
            continue
        if folder.name.endswith(_LEFTOVER_SUFFIX):
            claimed = folder
        elif (folder / "kalmetra" / "locales" / "en.json").is_file():
            claimed = folder.with_name(folder.name + _LEFTOVER_SUFFIX)
            try:
                folder.rename(claimed)  # Windows refuses while a running Kalmetra still uses a file in it
            except OSError:
                continue
        else:
            continue  # another program's
        try:
            shutil.rmtree(claimed)
        except OSError:
            continue  # the next start finishes it
        removed.append(folder)
    return removed
