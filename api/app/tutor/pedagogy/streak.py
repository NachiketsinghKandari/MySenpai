"""Real weekly streak from ``activity_days``.

Pure date arithmetic: callers fetch a user's activity dates and pass them
with "today" (already local). Weeks are ISO weeks starting Monday. The
streak counts consecutive weeks with at least one activity day, anchored
at the current week — or at last week when this week has no activity yet,
so a streak is not shown as broken before the week is over.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo


class StreakInfo(NamedTuple):
    streak_weeks: int
    this_week_days: int


def monday_of(day: date) -> date:
    """The Monday starting ``day``'s ISO week."""
    return day - timedelta(days=day.weekday())


def to_local_date(moment: datetime, zone: ZoneInfo | str) -> date:
    """The calendar date of ``moment`` in ``zone``; naive input is UTC."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    resolved = ZoneInfo(zone) if isinstance(zone, str) else zone
    return moment.astimezone(resolved).date()


def compute_streak(days: Iterable[date], today: date) -> StreakInfo:
    """Weeks in a row and distinct days this week, ignoring future days."""
    present = {day for day in days if day <= today}
    if not present:
        return StreakInfo(streak_weeks=0, this_week_days=0)

    this_monday = monday_of(today)
    this_week_days = sum(1 for day in present if monday_of(day) == this_monday)
    weeks_present = {monday_of(day) for day in present}

    if this_monday in weeks_present:
        anchor = this_monday
    elif this_monday - timedelta(days=7) in weeks_present:
        anchor = this_monday - timedelta(days=7)
    else:
        return StreakInfo(streak_weeks=0, this_week_days=this_week_days)

    weeks = 0
    cursor = anchor
    while cursor in weeks_present:
        weeks += 1
        cursor -= timedelta(days=7)
    return StreakInfo(streak_weeks=weeks, this_week_days=this_week_days)
