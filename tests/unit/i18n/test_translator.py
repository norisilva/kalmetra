import json
import string
from importlib.resources import files

import pytest

from kalmetra.i18n.translator import (
    SUPPORTED_LANGUAGES,
    LocaleCatalogs,
    Translator,
    detect_language,
    load_translator,
)
from kalmetra.main import LOCALE_PACKAGES


CATALOGS = LOCALE_PACKAGES


def locale_messages(language: str, catalog: str) -> dict[str, str]:
    return json.loads(files(catalog).joinpath(f"{language}.json").read_text("utf-8"))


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


@pytest.mark.parametrize("catalog", CATALOGS)
@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_every_language_has_every_english_message(language, catalog):
    assert set(locale_messages(language, catalog)) == set(locale_messages("en", catalog))


@pytest.mark.parametrize("catalog", CATALOGS)
@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_every_message_uses_the_same_placeholders_as_english(language, catalog):
    english = locale_messages("en", catalog)
    for key, message in locale_messages(language, catalog).items():
        assert placeholders(message) == placeholders(english[key]), key


@pytest.mark.parametrize("catalog", CATALOGS[1:])
def test_game_messages_stay_under_the_game_id(catalog):
    game_id = catalog.split(".")[-2]

    assert [key for key in locale_messages("en", catalog) if not key.startswith(f"{game_id}.")] == []


def test_a_catalog_without_the_language_falls_back_to_english(monkeypatch):
    monkeypatch.setattr("kalmetra.i18n.translator.SUPPORTED_LANGUAGES", ("en", "pt-BR", "es"))

    assert load_translator("es", CATALOGS)("f1_25.session_type.race") == "Race"


def test_game_messages_come_from_the_game_catalog():
    assert load_translator("pt-BR", CATALOGS)("f1_25.session_type.race") == "Corrida"


def test_lookup_tells_a_missing_message_apart():
    translate = Translator({"hello": "Hello"}, fallback={})

    assert (translate.lookup("hello"), translate.lookup("missing.key")) == ("Hello", None)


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


def test_a_whole_language_comes_with_english_filling_the_gaps():
    catalogs = LocaleCatalogs(CATALOGS, default_language="pt-BR")

    portuguese = catalogs.messages("pt-BR")

    assert portuguese["index.added"] == "Histórico atualizado com {file}."
    assert portuguese["f1_25.track.jeddah"]
    assert set(portuguese) >= set(catalogs.messages("en"))
    assert catalogs.messages("xx") is None
    assert (catalogs.languages, catalogs.default_language) == (SUPPORTED_LANGUAGES, "pt-BR")
