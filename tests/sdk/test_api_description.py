import dataclasses
import inspect
import json
import os
import types
import typing
from datetime import datetime
from pathlib import Path

import pytest

import kalmetra_sdk
from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.adapters.inbound.http_api.schemas import API_VERSION
from kalmetra.adapters.outbound.sqlite.history_reader import SqliteHistoryReader
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, load_translator
from kalmetra_sdk.client import MAX_PAGE

DESCRIPTION = Path(__file__).parents[2] / "sdk" / "openapi.json"
SDK_MODELS = ["Info", "Player", "Session", "SessionList", "Car", "SessionWithCars", "Lap", "Languages"]


def current_description() -> dict:
    app = create_app(SqliteHistoryReader(Path("never-read.db")), load_translator("en"), version="unused", locales=LocaleCatalogs((CORE_CATALOG,), "en"),
                     dashboard_directory=None)
    description = app.openapi()
    description["info"]["version"] = str(API_VERSION)  # the API's version, not the release's
    return description


def saved_description() -> dict:
    return json.loads(DESCRIPTION.read_text(encoding="utf-8"))


def test_the_saved_description_is_the_api_as_it_is():
    current = current_description()
    if os.environ.get("KALMETRA_UPDATE_DESCRIPTION"):
        DESCRIPTION.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    assert saved_description() == current, "the API changed: run with KALMETRA_UPDATE_DESCRIPTION=1 and update both kits"


@pytest.mark.parametrize("model", SDK_MODELS)
def test_the_python_kit_has_every_field_of_the_api(model):
    properties = saved_description()["components"]["schemas"][model]["properties"]

    assert [field.name for field in dataclasses.fields(getattr(kalmetra_sdk, model))] == list(properties)


@pytest.mark.parametrize("model", SDK_MODELS)
def test_the_python_kit_types_every_field_as_the_api(model):
    schema = saved_description()["components"]["schemas"][model]
    hints = typing.get_type_hints(getattr(kalmetra_sdk, model))

    assert schema["required"] == list(schema["properties"])
    assert {name: kit_type(hints[name]) for name in schema["properties"]} == {
        name: api_type(field) for name, field in schema["properties"].items()}


def test_the_python_kit_sends_every_filter_of_the_api():
    route = saved_description()["paths"]["/v1/sessions"]["get"]["parameters"]
    sessions = inspect.signature(kalmetra_sdk.KalmetraClient.sessions).parameters
    walk = inspect.signature(kalmetra_sdk.KalmetraClient.all_sessions).parameters
    limit = next(parameter["schema"] for parameter in route if parameter["name"] == "limit")

    assert list(sessions)[1:] == [parameter["name"] for parameter in route]
    assert list(walk)[1:] == ["page_size", *(name for name in list(sessions)[1:] if name not in ("limit", "offset"))]
    assert (sessions["limit"].default, MAX_PAGE) == (limit["default"], limit["maximum"])


def api_type(field: dict) -> tuple[str, bool]:
    kinds = field.get("anyOf", [field])
    (kind,) = [kind for kind in kinds if kind.get("type") != "null"]
    name = kind["$ref"].rsplit("/", 1)[1] if "$ref" in kind else kind["type"] + (f"/{kind['format']}" if "format" in kind else "")
    return name, len(kinds) > 1


KIT_TYPES = {int: "integer", str: "string", bool: "boolean", list: "array", tuple: "array", dict: "object",
             datetime: "string"}


def kit_type(hint) -> tuple[str, bool]:
    kinds = typing.get_args(hint) if isinstance(hint, types.UnionType) else (hint,)
    (kind,) = [kind for kind in kinds if kind is not type(None)]
    origin = typing.get_origin(kind) or kind
    return (origin.__name__ if dataclasses.is_dataclass(origin) else KIT_TYPES[origin]), len(kinds) > 1
