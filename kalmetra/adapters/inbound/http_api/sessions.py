from datetime import datetime, timedelta, timezone
from typing import Annotated, TypeVar

from fastapi import APIRouter, Query

from kalmetra.adapters.inbound.http_api.errors import ResourceNotFound
from kalmetra.adapters.inbound.http_api.schemas import Car, Lap, LapList, Session, SessionList, SessionWithCars
from kalmetra.application.ports import HistoryReader
from kalmetra.domain.history import EARLIEST_MS, LATEST_MS, SessionFilter, SessionKey

MAX_PAGE = 500
MAX_OFFSET = 2**31 - 1
_Found = TypeVar("_Found")


def _milliseconds(moment: datetime | None) -> int | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    milliseconds = (moment - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(milliseconds=1)
    return min(max(milliseconds, EARLIEST_MS), LATEST_MS)  # a zone can push the calendar's ends past them


def _key(session_id: str) -> SessionKey:
    key = SessionKey.parse(session_id)
    if key is None:
        raise ResourceNotFound("session-not-found")
    return key


def _found(value: _Found | None) -> _Found:
    if value is None:
        raise ResourceNotFound("session-not-found")
    return value


def sessions_router(history: HistoryReader) -> APIRouter:
    router = APIRouter(prefix="/v1/sessions")

    @router.get("")
    def sessions(
        game: str | None = None,
        category: str | None = None,
        session_type: str | None = None,
        track: str | None = None,
        online: bool | None = None,
        finished: bool | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 50,
        offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
    ) -> SessionList:
        session_filter = SessionFilter(game, category, session_type, track, online, finished,
                                       _milliseconds(since), _milliseconds(until))
        page = history.sessions(session_filter, limit, offset)
        return SessionList(sessions=[Session.of(stored) for stored in page.sessions], total=page.total,
                           limit=limit, offset=offset)

    @router.get("/{session_id}")
    def session(session_id: str) -> SessionWithCars:
        key = _key(session_id)
        stored, cars = _found(history.session(key)), _found(history.cars(key))
        return SessionWithCars(**Session.of(stored).model_dump(), cars=[Car.of(car) for car in cars])

    @router.get("/{session_id}/laps")
    def laps(session_id: str, car: Annotated[int | None, Query(ge=0)] = None) -> LapList:
        return LapList(laps=[Lap.of(lap) for lap in _found(history.laps(_key(session_id), car))])

    return router
