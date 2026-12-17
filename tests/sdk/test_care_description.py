import json
import os
from pathlib import Path

from fastapi import APIRouter, FastAPI

from kalmetra.care.adapters.live.live_care_api import LiveCareApi
from kalmetra.care.adapters.live.live_board import Board, LiveAlert
from kalmetra.care.adapters.live.live_feed import State
from kalmetra.care.adapters.live.signal_words import MOMENTS
from kalmetra.care.application.alert_rules import ALERT_SPECS
from tests.sdk.test_api_description import broken_promises

DESCRIPTION = Path(__file__).parents[2] / "sdk" / "openapi-care.json"

# What other programs rely on: a name is never renamed or taken out, only added.
PROMISED_ALERTS = {"start_light", "lights_out", "red_flag", "safety_car", "virtual_safety_car", "yellow_flag",
                   "blue_flag", "pit_speeding", "pit_limiter_on", "overtake_aid", "penalty_pending",
                   "track_limit_warning", "lap_invalidated", "car_alongside",
                   "break_reminder"}
PROMISED_MOMENTS = {"start_light", "lights_out", "red_flag"}


def current_description() -> dict:
    care = APIRouter(prefix="/v1/care")
    care.include_router(LiveCareApi(None).router())
    app = FastAPI(title="Kalmetra Care, live", version="1")
    app.include_router(care)
    return app.openapi()


def saved_description() -> dict:
    return json.loads(DESCRIPTION.read_text(encoding="utf-8"))


def test_the_saved_description_is_the_alerts_api_as_it_is():
    current = current_description()
    if os.environ.get("KALMETRA_UPDATE_DESCRIPTION"):
        broken = broken_promises(saved_description(), current) if DESCRIPTION.exists() else []
        assert not broken or os.environ.get("KALMETRA_BREAKING_CHANGE"), (
            f"this breaks programs that follow the alerts, so it waits for a new contract version: {broken}")
        DESCRIPTION.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    assert saved_description() == current, "the alerts changed: run with KALMETRA_UPDATE_DESCRIPTION=1 and update both kits"


def test_no_alert_name_is_renamed_or_taken_out():
    assert PROMISED_ALERTS <= ALERT_SPECS.keys()
    assert PROMISED_MOMENTS <= set(MOMENTS.values())


def test_every_board_names_its_contract_and_the_text_of_each_alert():
    board = Board(state=State.PLAYING, alerts=[LiveAlert(id=1, alert="blue_flag", priority=2, side="both", at=1.0)])

    shown = json.loads(board.model_dump_json(by_alias=True))

    assert shown["schema"] == "kalmetra.care.alerts.v1"
    assert shown["alerts"][0]["text_key"] == "care.alert.blue_flag"

