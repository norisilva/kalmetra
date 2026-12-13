from datetime import datetime, timedelta, timezone

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def from_datetime(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def from_seconds(seconds: float) -> str:
    # From the epoch, not datetime.fromtimestamp: Windows refuses years past 3000.
    return from_datetime(_EPOCH + timedelta(seconds=seconds))


def from_milliseconds(milliseconds: int) -> str:
    return from_datetime(_EPOCH + timedelta(milliseconds=milliseconds))


def to_milliseconds(text: str) -> int:
    return (datetime.fromisoformat(text) - _EPOCH) // timedelta(milliseconds=1)


def now() -> str:
    return from_datetime(datetime.now(timezone.utc))
