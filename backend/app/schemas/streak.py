from datetime import date, datetime

from pydantic import BaseModel, Field


class StreakDay(BaseModel):
    date: date
    state: str  # studied | rested | repaired | missed | today | before
    count: int  # lessons that day, for shading the activity strip


class RepairOffer(BaseModel):
    """Yesterday broke the streak; doing `needed` lessons today brings `at_stake` days back."""

    at_stake: int
    needed: int
    done: int


class LevelInfo(BaseModel):
    level: int
    title: str
    xp: int
    progress: float  # 0..1 through the current level
    xp_to_next: int


class StreakResponse(BaseModel):
    """The study habit, account-wide. Never an input to what gets taught — see app/engagement."""

    current: int
    longest: int
    studied_today: bool
    flame: str  # out | ember | blaze | gold | legend
    rest_days: int
    max_rest_days: int
    next_rest_day_in: int
    last_milestone: int | None
    next_milestone: int | None
    # The daily goal ring.
    daily_goal: int
    daily_goal_label: str  # Casual | Regular | Serious | Intense
    today_lessons: int
    goal_met_today: bool
    repair: RepairOffer | None
    level: LevelInfo
    timezone: str
    days: list[StreakDay]


class DailyGoalUpdate(BaseModel):
    daily_goal: int = Field(description="One of the presets: 1, 3, 5 or 10.")


class AchievementOut(BaseModel):
    key: str
    title: str
    description: str
    category: str
    tier: str
    unlocked: bool
    unlocked_at: datetime | None
    new: bool  # earned and not yet celebrated
    value: int
    threshold: int
    progress: float


class AchievementsResponse(BaseModel):
    unlocked_count: int
    total: int
    new_count: int
    achievements: list[AchievementOut]
