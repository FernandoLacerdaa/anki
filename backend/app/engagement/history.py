"""Reading the student's learning history, in their own timezone.

The one place the engagement layer touches the database. Everything downstream (streak, levels,
achievements) is a pure function of what this returns, so each rule stays testable without a DB.

A LESSON is one piece of teaching the student engaged with — a distinct content item — not one tap.
Pressing "another analogy" three times on the same card is one lesson, not three, so neither XP nor
the daily goal can be farmed by tapping.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from app.core.time_utils import ensure_aware
from app.db.models import ReviewLog, ReviewState
from app.engagement.achievements import EngagementStats
from app.pipeline.student_model.knowledge_state import UNDERSTOOD_PLUS_STATES

COMEBACK_GAP_DAYS = 8  # a gap of 8+ days between study days = at least a full week away
EARLY_BIRD_BEFORE_HOUR = 8
NIGHT_OWL_FROM_HOUR = 23


def zone(name: str | None) -> ZoneInfo:
    """The student's timezone, or UTC if it's missing or unknown — a bad zone degrades to a slightly
    wrong day boundary, never to a failed request."""
    try:
        return ZoneInfo(name) if name else ZoneInfo("UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


@dataclass
class History:
    lesson_times: list[datetime] = field(default_factory=list)  # local, one per lesson
    concepts_learned: int = 0

    @property
    def activity(self) -> dict[date, int]:
        return dict(Counter(t.date() for t in self.lesson_times))


def load_history(db: Session, user_id: str, tz: ZoneInfo) -> History:
    rows = (
        db.query(ReviewLog.content_item_id, ReviewLog.created_at)
        .filter(ReviewLog.user_id == user_id)
        .order_by(ReviewLog.created_at.asc())
        .all()
    )
    # One lesson per (local day, content item): repeated taps on one card count once. Timestamps are
    # stored in UTC and moved into the student's zone BEFORE taking the date.
    first_seen: dict[tuple[date, str], datetime] = {}
    for content_item_id, created_at in rows:
        local = ensure_aware(created_at).astimezone(tz)
        first_seen.setdefault((local.date(), content_item_id), local)

    learned = (
        db.query(ReviewState)
        .filter(ReviewState.user_id == user_id, ReviewState.knowledge_state.in_(UNDERSTOOD_PLUS_STATES))
        .count()
    )
    return History(lesson_times=sorted(first_seen.values()), concepts_learned=learned)


def build_stats(history: History, longest_streak: int, repairs: int, daily_goal: int) -> EngagementStats:
    per_day = Counter(t.date() for t in history.lesson_times)
    days = sorted(per_day)

    # A perfect week is a Monday–Sunday ISO week with a lesson on all seven days.
    weeks: dict[tuple[int, int], set[int]] = {}
    for d in days:
        iso = d.isocalendar()
        weeks.setdefault((iso[0], iso[1]), set()).add(iso[2])

    return EngagementStats(
        total_lessons=len(history.lesson_times),
        concepts_learned=history.concepts_learned,
        longest_streak=longest_streak,
        best_day_lessons=max(per_day.values(), default=0),
        goal_days=sum(1 for n in per_day.values() if n >= daily_goal),
        perfect_weeks=sum(1 for weekdays in weeks.values() if len(weekdays) == 7),
        early_bird=len({t.date() for t in history.lesson_times if t.hour < EARLY_BIRD_BEFORE_HOUR}),
        night_owl=len({t.date() for t in history.lesson_times if t.hour >= NIGHT_OWL_FROM_HOUR}),
        comebacks=sum(1 for a, b in zip(days, days[1:]) if (b - a).days >= COMEBACK_GAP_DAYS),
        repairs=repairs,
    )
