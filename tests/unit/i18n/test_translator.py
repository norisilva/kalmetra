import json
import string
from importlib.resources import files

import pytest

from kalmetra.i18n.translator import SUPPORTED_LANGUAGES, Translator, detect_language, load_translator


def locale_messages(language: str) -> dict[str, str]:
    return json.loads(files("kalmetra.locales").joinpath(f"{language}.json").read_text("utf-8"))


def locale_keys(language: str) -> set[str]:
    return set(locale_messages(language))


def placeholders(message: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(message) if name}


def test_message_is_formatted_with_its_parameters():
    translate = Translator({"hello": "Hello, {name}!"}, fallback={})

    assert translate("hello", name="Nori") == "Hello, Nori!"


def test_missing_message_falls_back_to_english():
    translate = Translator({}, fallback={"hello": "Hello"})

    assert translate("hello") == "Hello"


def test_unknown_key_shows_the_key_itself():
    assert Translator({}, fallback={})("missing.key") == "missing.key"


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_every_language_has_every_english_message(language):
    assert locale_keys(language) == locale_keys("en")


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_every_message_uses_the_same_placeholders_as_english(language):
    english = locale_messages("en")
    for key, message in locale_messages(language).items():
        assert placeholders(message) == placeholders(english[key]), key


def test_brazilian_portuguese_is_loaded_from_its_language_file():
    assert load_translator("pt-BR")("record.reason.shutdown") != load_translator("en")("record.reason.shutdown")


@pytest.mark.parametrize(
    ("explicit", "environment", "system", "expected"),
    [
        ("pt-BR", None, "en_US", "pt-BR"),
        (None, "pt-BR", "en_US", "pt-BR"),
        (None, None, "pt_BR", "pt-BR"),
        (None, None, "Portuguese_Brazil", "pt-BR"),
        (None, None, "de_DE", "en"),
        (None, None, None, "en"),
        ("xx", None, None, "en"),
    ],
)
def test_language_comes_from_option_then_environment_then_system(explicit, environment, system, expected):
    assert detect_language(explicit, environment, system) == expected
