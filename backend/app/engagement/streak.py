"""The study streak — how many days in a row the student has learned something.

Computed, never stored. Every learning interaction on the watch already writes a timestamped
ReviewLog row, so the streak is a pure function of that history: there is no streak table to fall out
of sync with what actually happened, no migration, and it is correct retroactively for history that
predates this feature.

The rules, and why each one exists:

* A day counts when the student LEARNED something — any lesson interaction on the watch — not when
  an app was opened. The documented failure mode of streaks is users doing "meaningless filler
  activities just to keep the counter alive"; counting app opens would build exactly that. The phone
  is not even where learning happens.

* Missing a day spends a REST DAY if one is held, and the streak survives it. Forgiveness measurably
  helps: Duolingo's streak freeze cut churn among at-risk users by 21%, and research on goal pursuit
  finds that some slack increases long-term persistence over rigid rules.

* Rest days are EARNED — one per 7 days studied — and at most TWO are held. Duolingo found two
  freezes beat one and three were no better than two, so slack has a ceiling. Earning rather than
  buying them keeps the mechanic a reward for effort instead of a store, which would be both
  manipulative and wildly off-brand for a calm learning product.

* TODAY never breaks a streak. Until the day is over the student can still study, so an unstudied
  today is "at risk", not "missed".

* Days end at the student's local midnight. A 23:30 session in São Paulo is that day's study, not the
  next day's, and a UTC boundary would silently break streaks for anyone not in UTC.

* A single missed day with no rest day to cover it can be REPAIRED: do REPAIR_LESSONS lessons the
  next day and the miss is forgiven. Breaking a streak is the moment users are most likely to leave —
  Duolingo measured 40% lower 30-day retention after a break, and letting people earn the streak back
  within 48 hours recovered 18% of those who would have churned. Repair costs effort rather than
  money, and only reaches back one day: two missed days in a row are a real break.

* The DAILY GOAL is a separate, higher bar than the streak. One lesson keeps a streak alive; the goal
  (Casual 1 / Regular 3 / Serious 5 / Intense 10) fills a ring. Keeping them apart means an ambitious
  goal can never cost someone their streak, while the ring gives a reason to do a second and third
  lesson — the goal-gradient effect: a ring that is nearly closed pulls harder than one barely begun.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

STUDY_DAYS_PER_REST_DAY = 7
MAX_REST_DAYS = 2
REPAIR_LESSONS = 3  # lessons on the day after a miss that earn the missed day back
DAILY_GOAL_PRESETS = {1: "Casual", 3: "Regular", 5: "Serious", 10: "Intense"}
DEFAULT_DAILY_GOAL = 3
MILESTONES = (3, 7, 14, 30, 60, 100, 180, 365)
STRIP_DAYS = 35  # five weeks: enough to see a pattern, few enough to read at a glance


@dataclass
class DayCell:
    day: date
    # studied | rested | repaired | missed | today | before
    #   before   = earlier than the student's first ever study day, so not a "miss"
    #   repaired = missed, then earned back by the next day's repair lessons
    state: str
    count: int = 0  # learning interactions that day, for shading


@dataclass
class PendingRepair:
    """Yesterday broke the streak, and today can still earn it back."""

    at_stake: int  # the streak that comes back if the repair is completed
    needed: int  # lessons required today
    done: int  # lessons done today so far


@dataclass
class Streak:
    current: int = 0
    longest: int = 0
    studied_today: bool = False
    rest_days: int = 0
    # Study days still needed to earn the next rest day (0 when the cap is already held).
    next_rest_day_in: int = STUDY_DAYS_PER_REST_DAY
    last_milestone: int | None = None
    next_milestone: int | None = MILESTONES[0]
    days: list[DayCell] = field(default_factory=list)
    # The daily goal ring.
    daily_goal: int = DEFAULT_DAILY_GOAL
    today_lessons: int = 0
    goal_met_today: bool = False
    # Set only while a repair is still possible (the day after a miss).
    repair: PendingRepair | None = None
    # How many times a streak has been earned back — history for the "Saved it" achievement.
    repairs_used: int = 0


def compute_streak(activity: dict[date, int], today: date, daily_goal: int = DEFAULT_DAILY_GOAL) -> Streak:
    """`activity` maps a LOCAL calendar date to how many lessons happened on it.

    Replays history day by day from the first study day. Deterministic: the same history always
    produces the same streak, which is what makes every rule above testable in isolation.
    """
    daily_goal = max(1, daily_goal)
    result = Streak(daily_goal=daily_goal)
    result.today_lessons = activity.get(today, 0)
    result.goal_met_today = result.today_lessons >= daily_goal
    studied_days = sorted(d for d, n in activity.items() if n > 0 and d <= today)
    if not studied_days:
        result.days = _strip({}, set(), set(), today, first_day=None)
        return result

    first = studied_days[0]
    streak = longest = rest = since_award = 0
    rested: set[date] = set()
    repaired: set[date] = set()
    pending: PendingRepair | None = None

    day = first
    while day <= today:
        if activity.get(day, 0) > 0:
            streak += 1
            since_award += 1
            if since_award == STUDY_DAYS_PER_REST_DAY:
                rest = min(MAX_REST_DAYS, rest + 1)
                since_award = 0
        elif day == today:
            pass  # still time to study — today can't break anything
        elif streak > 0 and rest > 0:
            rest -= 1
            rested.add(day)  # the streak survives this day but does not grow on it
        elif streak > 0 and activity.get(day + timedelta(days=1), 0) >= REPAIR_LESSONS:
            # Earned back by the next day's lessons. Rest days are spent first because they are
            # free; repair is the fallback that costs effort.
            repaired.add(day)
        elif streak > 0 and day + timedelta(days=1) == today:
            # Still repairable: today isn't over. The streak is tentatively broken — if the student
            # studies once today, the honest count is 1, not the old streak plus one — but what is
            # at stake is remembered, so the screen can offer to win it back.
            pending = PendingRepair(at_stake=streak, needed=REPAIR_LESSONS, done=activity.get(today, 0))
            streak = 0
            rest = 0
            since_award = 0
        else:
            # A real break. Rest days protect a streak; with no streak left there is nothing for
            # them to protect, so they go with it — the next streak earns its own.
            streak = 0
            rest = 0
            since_award = 0
        longest = max(longest, streak)
        day += timedelta(days=1)

    result.current = streak
    result.longest = longest
    result.studied_today = activity.get(today, 0) > 0
    result.rest_days = rest
    result.next_rest_day_in = 0 if rest >= MAX_REST_DAYS else STUDY_DAYS_PER_REST_DAY - since_award
    result.last_milestone = max((m for m in MILESTONES if m <= streak), default=None)
    result.next_milestone = next((m for m in MILESTONES if m > streak), None)
    result.days = _strip(activity, rested, repaired, today, first_day=first)
    result.repair = pending
    result.repairs_used = len(repaired)
    return result


def _strip(
    activity: dict[date, int],
    rested: set[date],
    repaired: set[date],
    today: date,
    first_day: date | None,
) -> list[DayCell]:
    cells = []
    for offset in range(STRIP_DAYS - 1, -1, -1):
        day = today - timedelta(days=offset)
        count = activity.get(day, 0)
        if count > 0:
            state = "studied"
        elif day == today:
            state = "today"
        elif day in rested:
            state = "rested"
        elif day in repaired:
            state = "repaired"
        elif first_day is None or day < first_day:
            state = "before"
        else:
            state = "missed"
        cells.append(DayCell(day=day, state=state, count=count))
    return cells


FLAME_TIERS = ((100, "legend"), (30, "gold"), (7, "blaze"), (1, "ember"))


def flame_tier(streak: int) -> str:
    """The streak's flame, evolving as it grows: ember (1-6), blaze (7-29), gold (30-99), legend (100+).

    Decided here, not in each client, so the phone, the watch and the web always agree on what a
    14-day streak looks like. The thresholds sit on the milestones that matter: Duolingo found a
    week-plus streak is where drop-off falls sharply, so the first change of colour is at 7.
    """
    for floor, tier in FLAME_TIERS:
        if streak >= floor:
            return tier
    return "out"
