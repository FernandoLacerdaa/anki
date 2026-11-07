"""Per-user limits on the things that cost money.

Every user shares one AI provider key, so one user — or one script — must not be able to spend
everyone's budget. Two things cost: an upload (ingestion is most of the LLM spend: extraction,
metadata, the opportunity pool, expansion), and a lesson served (cheap from the pool, but each one
can trigger a refill or a live generation). Each is a rolling window over `usage_events`, so a limit
always has a concrete answer to "when can I do this again?".

The numbers live in settings (UPLOADS_PER_MONTH, LESSONS_PER_DAY, MAX_UPLOAD_MB; 0 = unlimited), so
changing a plan is a config change. Hitting a limit is a 429 whose detail is a sentence a person can
read, shown as-is by the phone and the watch.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.time_utils import ensure_aware
from app.db.models import UsageEvent, User


@dataclass(frozen=True)
class Limit:
    kind: str
    window: timedelta
    noun: str  # "upload" / "lesson", for the message
    period: str  # "in any 30 days" / "a day"

    @property
    def allowed(self) -> int:
        settings = get_settings()
        return settings.uploads_per_month if self.kind == "upload" else settings.lessons_per_day


UPLOADS = Limit(kind="upload", window=timedelta(days=30), noun="upload", period="in any 30 days")
LESSONS = Limit(kind="lesson", window=timedelta(days=1), noun="lesson", period="a day")


@dataclass(frozen=True)
class Usage:
    used: int
    limit: int  # 0 = unlimited
    window_days: int
    next_free_at: datetime | None  # when the oldest counted use leaves the window; None if not full


def usage(db: Session, user: User, limit: Limit, now: datetime | None = None) -> Usage:
    now = now or datetime.now(timezone.utc)
    events = (
        db.query(UsageEvent.created_at)
        .filter(UsageEvent.user_id == user.id, UsageEvent.kind == limit.kind, UsageEvent.created_at > now - limit.window)
        .order_by(UsageEvent.created_at.asc())
        .all()
    )
    allowed = limit.allowed
    used = len(events)
    next_free = None
    if allowed and used >= allowed:
        # The use that frees a slot is the one that makes the count drop below the limit.
        next_free = ensure_aware(events[used - allowed][0]) + limit.window
    return Usage(used=used, limit=allowed, window_days=limit.window.days, next_free_at=next_free)


def charge(db: Session, user: User, limit: Limit) -> None:
    """Refuse with a 429 if the user is at their limit; otherwise count one use. Commits.

    Called BEFORE the expensive work, so a refused request costs nothing. A request that then fails
    for another reason has still been counted — a deliberate simplification: refunds would need the
    failure to be known to be free, and most failures here happen after the LLM was already called."""
    now = datetime.now(timezone.utc)
    current = usage(db, user, limit, now)
    if current.limit and current.used >= current.limit:
        wait = current.next_free_at - now if current.next_free_at else limit.window
        raise HTTPException(
            status_code=429,
            detail=(
                f"You've reached your limit of {current.limit} {limit.noun}s {limit.period}. "
                f"You can {'upload' if limit.kind == 'upload' else 'study'} again in {_humanize(wait)}."
            ),
            headers={"Retry-After": str(max(1, int(wait.total_seconds())))},
        )
    db.add(UsageEvent(user_id=user.id, kind=limit.kind, created_at=now))
    db.commit()


def max_upload_bytes() -> int:
    return get_settings().max_upload_mb * 1024 * 1024


def _humanize(delta: timedelta) -> str:
    minutes = max(1, int(delta.total_seconds() // 60))
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    hours = round(minutes / 60)
    if hours < 48:
        return f"{hours} hour{'s' if hours != 1 else ''}"
    days = round(hours / 24)
    return f"{days} days"
