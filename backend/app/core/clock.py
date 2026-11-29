"""Simulation-aware clock. NEVER call datetime.utcnow() elsewhere; use clock.now()."""
from datetime import datetime, timedelta, timezone

_offset = timedelta(0)


def _real() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def now() -> datetime:
    return _real() + _offset


def is_simulated() -> bool:
    return _offset != timedelta(0)


def get_offset_seconds() -> float:
    return _offset.total_seconds()


def set_offset_seconds(s: float) -> None:
    global _offset
    _offset = timedelta(seconds=s)


def advance(hours: float) -> datetime:
    global _offset
    _offset += timedelta(hours=hours)
    return now()


def reset() -> None:
    set_offset_seconds(0)


def iso(dt: datetime | None) -> str | None:
    return dt.replace(microsecond=0).isoformat() + "Z" if dt else None


def to_ist(dt: datetime) -> datetime:
    return dt + timedelta(hours=5, minutes=30)
