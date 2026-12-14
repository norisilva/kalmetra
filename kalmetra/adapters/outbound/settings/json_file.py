import dataclasses
import json
import os
import tempfile
from pathlib import Path

from kalmetra.domain.settings import InvalidSettings, Settings


FORMAT_VERSION = 1


class JsonSettingsFile:
    def __init__(self, path: Path, defaults: Settings = Settings()) -> None:
        self._path = path
        self._defaults = defaults

    def load(self) -> Settings:
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            known = {field.name for field in dataclasses.fields(Settings)}
            return dataclasses.replace(self._defaults, **{name: value for name, value in saved.items() if name in known})
        except (OSError, ValueError, AttributeError, TypeError, InvalidSettings):
            return self._defaults  # missing or damaged: the defaults, until the settings screen saves again

    def save(self, settings: Settings) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps({"version": FORMAT_VERSION, **dataclasses.asdict(settings)}, indent=2) + "\n"
        # A draft of its own for each save, so two saves at once never write into the same one.
        handle, draft = tempfile.mkstemp(prefix=self._path.name + ".", suffix=".tmp", dir=self._path.parent)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                file.write(content)
            os.replace(draft, self._path)  # a crash mid-save keeps the old file whole
        except OSError:
            Path(draft).unlink(missing_ok=True)
            raise
