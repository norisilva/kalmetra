import json
from collections.abc import Mapping
from importlib.resources import files

DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "pt-BR")
_SYSTEM_LOCALE_PREFIXES = {"pt": "pt-BR", "portuguese": "pt-BR", "en": "en", "english": "en"}


class Translator:
    def __init__(self, messages: Mapping[str, str], fallback: Mapping[str, str]) -> None:
        self._messages = messages
        self._fallback = fallback

    def __call__(self, key: str, **params: object) -> str:
        template = self._messages.get(key) or self._fallback.get(key) or key
        return template.format(**params)


def _read_messages(language: str) -> dict[str, str]:
    return json.loads(files("kalmetra.locales").joinpath(f"{language}.json").read_text("utf-8"))


def load_translator(language: str) -> Translator:
    fallback = _read_messages(DEFAULT_LANGUAGE)
    messages = _read_messages(language) if language in SUPPORTED_LANGUAGES else fallback
    return Translator(messages, fallback)


def detect_language(explicit: str | None, environment: str | None, system_locale: str | None) -> str:
    for candidate in (explicit, environment):
        if candidate in SUPPORTED_LANGUAGES:
            return candidate
    lowered = (system_locale or "").lower()
    for prefix, language in _SYSTEM_LOCALE_PREFIXES.items():
        if lowered.startswith(prefix):
            return language
    return DEFAULT_LANGUAGE
