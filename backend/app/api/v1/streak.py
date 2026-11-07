from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.accounts.deps import get_current_user
from app.db.models import User
from app.dependencies import get_db
from app.engagement.history import load_history, zone
from app.engagement.levels import compute_level
from app.engagement.streak import DAILY_GOAL_PRESETS, MAX_REST_DAYS, compute_streak, flame_tier
from app.schemas.streak import DailyGoalUpdate, LevelInfo, RepairOffer, StreakDay, StreakResponse

router = APIRouter(prefix="/streak", tags=["engagement"])


@router.get("", response_model=StreakResponse)
async def get_streak(
    tz: str | None = Query(None, description="IANA timezone, e.g. America/Sao_Paulo. Days end at local midnight."),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreakResponse:
    """The streak, today's goal ring, any repair on offer, and the student's level — everything the
    streak card needs, in one request. Derived from real lessons (see app/engagement), stored nowhere."""
    local = zone(tz)
    history = load_history(db, user.id, local)

    s = compute_streak(history.activity, datetime.now(local).date(), user.daily_goal)
    level = compute_level(len(history.lesson_times))

    return StreakResponse(
        current=s.current,
        longest=s.longest,
        studied_today=s.studied_today,
        flame=flame_tier(s.current),
        rest_days=s.rest_days,
        max_rest_days=MAX_REST_DAYS,
        next_rest_day_in=s.next_rest_day_in,
        last_milestone=s.last_milestone,
        next_milestone=s.next_milestone,
        daily_goal=s.daily_goal,
        daily_goal_label=DAILY_GOAL_PRESETS.get(s.daily_goal, "Custom"),
        today_lessons=s.today_lessons,
        goal_met_today=s.goal_met_today,
        repair=RepairOffer(at_stake=s.repair.at_stake, needed=s.repair.needed, done=s.repair.done) if s.repair else None,
        level=LevelInfo(
            level=level.level,
            title=level.title,
            xp=level.xp,
            progress=round(level.progress, 4),
            xp_to_next=level.next_level_xp - level.xp,
        ),
        timezone=str(local),
        days=[StreakDay(date=c.day, state=c.state, count=c.count) for c in s.days],
    )


@router.put("/goal", response_model=DailyGoalUpdate)
async def set_daily_goal(
    request: DailyGoalUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DailyGoalUpdate:
    """Choose how many lessons close the daily ring. Presets only (1/3/5/10): a named commitment —
    Casual, Regular, Serious, Intense — is easier to choose and to keep than an arbitrary number."""
    if request.daily_goal not in DAILY_GOAL_PRESETS:
        raise HTTPException(status_code=422, detail=f"Daily goal must be one of {sorted(DAILY_GOAL_PRESETS)}")
    user.daily_goal = request.daily_goal
    db.commit()
    return DailyGoalUpdate(daily_goal=user.daily_goal)
