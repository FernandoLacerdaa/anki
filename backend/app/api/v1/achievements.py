from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.db.models import Achievement
from app.dependencies import get_db
from app.engagement.achievements import evaluate
from app.engagement.history import build_stats, load_history, zone
from app.engagement.streak import compute_streak
from app.schemas.streak import AchievementOut, AchievementsResponse

router = APIRouter(prefix="/achievements", tags=["engagement"])


@router.get("", response_model=AchievementsResponse)
async def list_achievements(
    tz: str | None = Query(None, description="IANA timezone — early bird / night owl are local hours."),
    db: Session = Depends(get_db),
) -> AchievementsResponse:
    """Every achievement, earned or not, with progress toward the locked ones.

    Earning is recorded here, the first time it is observed: the row gets `unlocked_at` now and
    `seen_at` null, so it comes back `new` until a client celebrates it and calls `/seen`. Once
    recorded, an achievement stays earned even if the count behind it later drops.
    """
    user = get_or_create_default_user(db)
    local = zone(tz)
    history = load_history(db, user.id, local)
    streak = compute_streak(history.activity, datetime.now(local).date(), user.daily_goal)
    statuses = evaluate(build_stats(history, streak.longest, streak.repairs_used, user.daily_goal))

    stored = {a.key: a for a in db.query(Achievement).filter(Achievement.user_id == user.id).all()}
    for status in statuses:
        if status.earned and status.definition.key not in stored:
            row = Achievement(user_id=user.id, key=status.definition.key, unlocked_at=datetime.now(timezone.utc))
            db.add(row)
            stored[row.key] = row
    db.commit()

    out = []
    for status in statuses:
        row = stored.get(status.definition.key)
        d = status.definition
        out.append(
            AchievementOut(
                key=d.key,
                title=d.title,
                description=d.description,
                category=d.category,
                tier=d.tier,
                unlocked=row is not None,
                unlocked_at=row.unlocked_at if row else None,
                new=row is not None and row.seen_at is None,
                value=d.threshold if row is not None else status.value,
                threshold=d.threshold,
                progress=1.0 if row is not None else round(status.progress, 4),
            )
        )
    return AchievementsResponse(
        unlocked_count=sum(1 for a in out if a.unlocked),
        total=len(out),
        new_count=sum(1 for a in out if a.new),
        achievements=out,
    )


@router.post("/seen", status_code=204)
async def mark_seen(db: Session = Depends(get_db)) -> None:
    """The client has celebrated the new achievements — don't celebrate them again, anywhere."""
    user = get_or_create_default_user(db)
    now = datetime.now(timezone.utc)
    db.query(Achievement).filter(Achievement.user_id == user.id, Achievement.seen_at.is_(None)).update(
        {Achievement.seen_at: now}, synchronize_session=False
    )
    db.commit()
