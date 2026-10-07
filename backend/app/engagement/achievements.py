"""Achievements — what the student has done, as badges worth collecting.

Designed against the research rather than for volume:

* Mostly LEARNING achievements. Badges for doing the core thing (lessons, concepts learned) retain
  better than badges for mere presence, and they cannot be earned by gaming a counter — they reward
  the point of the app.
* TIERED difficulty — bronze is a first session, gold is weeks of work. Retention rises with
  achievement difficulty, so the top tier is deliberately hard.
* PROGRESS IS VISIBLE for locked achievements. An unfinished bar creates pull (the Zeigarnik effect);
  a hidden goal creates none.
* RECOGNITION IS IMMEDIATE. The first time an achievement is earned it comes back marked `new` so the
  client can celebrate it once, at the moment it happens — not in a weekly summary.

Pure: `evaluate` takes stats and returns status. What has been unlocked (and when, and whether it has
been celebrated) is persisted by the API layer, because "new" needs memory and a badge, once earned,
must not disappear if the underlying count ever changes.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AchievementDef:
    key: str
    title: str
    description: str
    category: str  # learning | streak | habit
    tier: str  # bronze | silver | gold
    metric: str  # an EngagementStats field
    threshold: int


@dataclass
class EngagementStats:
    total_lessons: int = 0
    concepts_learned: int = 0
    longest_streak: int = 0
    best_day_lessons: int = 0
    goal_days: int = 0  # days the daily goal was met
    perfect_weeks: int = 0  # Monday–Sunday weeks studied every day
    early_bird: int = 0  # days with a lesson before 08:00 local
    night_owl: int = 0  # days with a lesson at or after 23:00 local
    comebacks: int = 0  # returns after a week or more away
    repairs: int = 0  # streaks earned back


ACHIEVEMENTS: tuple[AchievementDef, ...] = (
    # Learning — the point of the app.
    AchievementDef("first_lesson", "First lesson", "Complete your first lesson", "learning", "bronze", "total_lessons", 1),
    AchievementDef("first_insight", "First insight", "Learn your first concept", "learning", "bronze", "concepts_learned", 1),
    AchievementDef("lessons_25", "Getting into it", "Complete 25 lessons", "learning", "bronze", "total_lessons", 25),
    AchievementDef("concepts_10", "Building blocks", "Learn 10 concepts", "learning", "silver", "concepts_learned", 10),
    AchievementDef("lessons_100", "Centurion", "Complete 100 lessons", "learning", "silver", "total_lessons", 100),
    AchievementDef("marathon", "Marathon", "Complete 10 lessons in a day", "learning", "silver", "best_day_lessons", 10),
    AchievementDef("concepts_50", "Deep understanding", "Learn 50 concepts", "learning", "gold", "concepts_learned", 50),
    AchievementDef("lessons_500", "Scholar", "Complete 500 lessons", "learning", "gold", "total_lessons", 500),
    # Streaks.
    AchievementDef("streak_3", "On a roll", "Reach a 3-day streak", "streak", "bronze", "longest_streak", 3),
    AchievementDef("streak_7", "One week strong", "Reach a 7-day streak", "streak", "silver", "longest_streak", 7),
    AchievementDef("streak_30", "Unstoppable", "Reach a 30-day streak", "streak", "gold", "longest_streak", 30),
    AchievementDef("streak_100", "Legend", "Reach a 100-day streak", "streak", "gold", "longest_streak", 100),
    # Habit — the shape of how you study.
    AchievementDef("ring_7", "Ring closer", "Meet your daily goal on 7 days", "habit", "silver", "goal_days", 7),
    AchievementDef("perfect_week", "Perfect week", "Study every day, Monday to Sunday", "habit", "silver", "perfect_weeks", 1),
    AchievementDef("early_bird", "Early bird", "Study before 8 AM", "habit", "bronze", "early_bird", 1),
    AchievementDef("night_owl", "Night owl", "Study after 11 PM", "habit", "bronze", "night_owl", 1),
    AchievementDef("comeback", "Comeback", "Return after a week away", "habit", "bronze", "comebacks", 1),
    AchievementDef("saved_it", "Saved it", "Earn back a broken streak", "habit", "bronze", "repairs", 1),
)

BY_KEY = {a.key: a for a in ACHIEVEMENTS}


@dataclass
class AchievementStatus:
    definition: AchievementDef
    value: int  # current value of the metric, capped at the threshold
    earned: bool

    @property
    def progress(self) -> float:
        return min(1.0, self.value / self.definition.threshold)


def evaluate(stats: EngagementStats) -> list[AchievementStatus]:
    results = []
    for a in ACHIEVEMENTS:
        value = int(getattr(stats, a.metric))
        results.append(AchievementStatus(definition=a, value=min(value, a.threshold), earned=value >= a.threshold))
    return results
