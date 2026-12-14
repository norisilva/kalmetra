import json
from collections.abc import Mapping, Sequence
from importlib.resources import files

CORE_CATALOG = "kalmetra.locales"
DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "pt-BR")
_SYSTEM_LOCALE_PREFIXES = {"pt": "pt-BR", "portuguese": "pt-BR", "en": "en", "english": "en"}


class Translator:
    def __init__(self, messages: Mapping[str, str], fallback: Mapping[str, str]) -> None:
        self._messages = messages
        self._fallback = fallback

    def __call__(self, key: str, **params: object) -> str:
        return (self.lookup(key) or key).format(**params)

    def lookup(self, key: str) -> str | None:
        return self._messages.get(key) or self._fallback.get(key)


def _read_messages(language: str, catalogs: Sequence[str]) -> dict[str, str]:
    messages: dict[str, str] = {}
    for catalog in catalogs:
        resource = files(catalog).joinpath(f"{language}.json")
        if resource.is_file():
            messages.update(json.loads(resource.read_text("utf-8")))
    return messages


def load_translator(language: str, catalogs: Sequence[str] = (CORE_CATALOG,)) -> Translator:
    """Catalogs are packages with one JSON file per language: the core one and one per game."""
    fallback = _read_messages(DEFAULT_LANGUAGE, catalogs)
    messages = _read_messages(language, catalogs) if language in SUPPORTED_LANGUAGES else fallback
    return Translator(messages, fallback)


class LocaleCatalogs:
    """Whole languages for a client that translates on its own, such as the dashboard."""

    def __init__(self, catalogs: Sequence[str], default_language: str) -> None:
        self._catalogs = catalogs
        self.default_language = default_language
        self.languages = SUPPORTED_LANGUAGES

    def messages(self, language: str) -> dict[str, str] | None:
        if language not in self.languages:
            return None
        return _read_messages(DEFAULT_LANGUAGE, self._catalogs) | _read_messages(language, self._catalogs)


def detect_language(explicit: str | None, environment: str | None, system_locale: str | None) -> str:
    for candidate in (explicit, environment):
        if candidate in SUPPORTED_LANGUAGES:
            return candidate
    lowered = (system_locale or "").lower()
    for prefix, language in _SYSTEM_LOCALE_PREFIXES.items():
        if lowered.startswith(prefix):
            return language
    return DEFAULT_LANGUAGE
