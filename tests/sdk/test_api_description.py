import copy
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
from kalmetra.application.updates import UpdateChecker
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, load_translator
from kalmetra_sdk.client import MAX_PAGE
from tests.fakes import FakeFolder, FakeReleases, FakeSettings, fake_game

DESCRIPTION = Path(__file__).parents[2] / "sdk" / "openapi.json"
SDK_MODELS = ["Info", "Player", "Session", "SessionList", "Car", "SessionWithCars", "Lap", "Languages", "Update",
              "KalmetraSettings", "KalmetraGame", "FolderPath"]


def current_description() -> dict:
    app = create_app(SqliteHistoryReader(Path("never-read.db")), load_translator("en"), version="unused",
                     locales=LocaleCatalogs((CORE_CATALOG,), "en"),
                     updates=UpdateChecker("unused", FakeReleases(), "unused"),
                     settings=FakeSettings(), game=fake_game(), folder=FakeFolder())
    description = app.openapi()
    description["info"]["version"] = str(API_VERSION)  # the API's version, not the release's
    return description


def saved_description() -> dict:
    return json.loads(DESCRIPTION.read_text(encoding="utf-8"))


def test_the_saved_description_is_the_api_as_it_is():
    current = current_description()
    if os.environ.get("KALMETRA_UPDATE_DESCRIPTION"):
        broken = broken_promises(saved_description(), current)
        assert not broken or os.environ.get("KALMETRA_BREAKING_CHANGE"), (
            f"this breaks programs that use the API, so it waits for a new major version: {broken}")
        DESCRIPTION.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    assert saved_description() == current, "the API changed: run with KALMETRA_UPDATE_DESCRIPTION=1 and update both kits"


def test_only_additions_keep_the_promise():
    saved = saved_description()
    added = copy.deepcopy(saved)
    added["components"]["schemas"]["Session"]["properties"]["weather"] = {"type": "string"}
    added["paths"]["/v1/sessions"]["get"]["parameters"].append({"name": "weather", "in": "query", "schema": {}})
    broken = copy.deepcopy(saved)
    del broken["components"]["schemas"]["Session"]["properties"]["track"]
    broken["components"]["schemas"]["Player"]["properties"]["laps_completed"] = {
        "anyOf": [{"type": "integer"}, {"type": "null"}]}
    del broken["paths"]["/v1/locales"]
    broken["paths"]["/v1/sessions"]["get"]["parameters"].append(
        {"name": "car", "in": "query", "required": True, "schema": {"type": "integer"}})
    game = next(parameter for parameter in broken["paths"]["/v1/sessions"]["get"]["parameters"]
                if parameter["name"] == "game")
    game["required"] = True

    assert broken_promises(saved, added) == []
    assert broken_promises(saved, broken) == [
        "GET /v1/locales is gone", "GET /v1/sessions now requires car", "GET /v1/sessions now requires game",
        "Player.laps_completed changed",
        "Session.track is gone"]


def test_a_value_renamed_or_a_field_not_always_sent_breaks_the_promise():
    def with_model(**schema) -> dict:
        return {"paths": {}, "components": {"schemas": {"State": schema}}}

    saved = with_model(enum=["playing", "waiting"], properties={"at": {}}, required=["at"])

    assert broken_promises(saved, with_model(enum=["playing", "waiting", "new"], properties={"at": {}},
                                             required=["at"])) == []
    assert broken_promises(saved, with_model(enum=["playing", "paused"], properties={"at": {}}, required=[])) == [
        "State lost the value waiting", "State.at is not always sent"]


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


def broken_promises(saved: dict, current: dict) -> list[str]:
    """What a program written for the saved description would find missing or changed."""
    broken = []
    for path, operations in saved["paths"].items():
        for method, operation in operations.items():
            now = current["paths"].get(path, {}).get(method)
            if now is None:
                broken.append(f"{method.upper()} {path} is gone")
                continue
            before = {parameter["name"]: parameter for parameter in operation.get("parameters", [])}
            after = {parameter["name"]: parameter for parameter in now.get("parameters", [])}
            for name, parameter in before.items():
                if name not in after:
                    broken.append(f"{method.upper()} {path} lost {name}")
                elif _meaning(parameter["schema"]) != _meaning(after[name]["schema"]):
                    broken.append(f"{method.upper()} {path} changed {name}")
                elif after[name].get("required") and not parameter.get("required"):
                    broken.append(f"{method.upper()} {path} now requires {name}")
            broken += [f"{method.upper()} {path} now requires {name}" for name, parameter in after.items()
                       if name not in before and parameter.get("required")]
    for model, schema in saved["components"]["schemas"].items():
        now = current["components"]["schemas"].get(model, {})
        broken += [f"{model} lost the value {value}" for value in schema.get("enum", [])
                   if value not in now.get("enum", [])]
        properties = now.get("properties", {})
        for field, kind in schema.get("properties", {}).items():
            if field not in properties:
                broken.append(f"{model}.{field} is gone")
            elif _meaning(kind) != _meaning(properties[field]):
                broken.append(f"{model}.{field} changed")
            elif field in schema.get("required", []) and field not in now.get("required", []):
                broken.append(f"{model}.{field} is not always sent")
    return sorted(broken)


def _meaning(schema: dict) -> dict:
    return {key: value for key, value in schema.items() if key not in ("title", "description")}
