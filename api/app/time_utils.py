"""Timezone helpers.

Storage stays in UTC. Anything a person reads — transcript headers, turn
stamps, labels, API payload dates — goes through here and is rendered in the
configured app timezone (Asia/Kolkata by default).
"""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

from .settings import get_settings


@lru_cache(maxsize=4)
def _zone(name: str) -> ZoneInfo:
    return ZoneInfo(name)


def app_zone() -> ZoneInfo:
    return _zone(get_settings().app_timezone)


def to_local(moment: datetime | None) -> datetime | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        # SQLite can hand back a naive column even when DateTime(timezone=True)
        # was requested. Those rows were written as UTC.
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(app_zone())


def local_now() -> datetime:
    return datetime.now(app_zone())


def zone_abbr() -> str:
    return local_now().tzname() or get_settings().app_timezone


__all__ = ["app_zone", "local_now", "to_local", "zone_abbr"]
