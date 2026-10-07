"""XP and levels — progress that is never taken away.

A streak runs on loss aversion: it can be lost, and that is exactly what makes it work. On its own
that is also what makes it anxious. Levels are the counterweight — XP only ever goes up, so a broken
streak costs the student their run but never their record of how much they have learned. Every lesson
is 10 XP, whatever the day, whatever the streak.

Each level costs a little more than the last (the XP to reach level L is 25·L·(L−1): 50, 150, 300,
500…), so early levels come quickly — a first session levels you up — and later ones mean something.
"""

from dataclasses import dataclass

XP_PER_LESSON = 10

# A name for the stage you're at, not just a number. Ranges are inclusive of their first level.
TITLES = (
    (1, "Curious"),
    (3, "Apprentice"),
    (5, "Student"),
    (8, "Scholar"),
    (12, "Expert"),
    (17, "Master"),
    (25, "Sage"),
)


@dataclass
class Level:
    level: int
    title: str
    xp: int  # total, ever
    level_floor_xp: int  # XP at which this level began
    next_level_xp: int  # XP at which the next level begins

    @property
    def progress(self) -> float:
        span = self.next_level_xp - self.level_floor_xp
        return 0.0 if span <= 0 else (self.xp - self.level_floor_xp) / span


def xp_for_level(level: int) -> int:
    return 25 * level * (level - 1)


def compute_level(total_lessons: int) -> Level:
    xp = max(0, total_lessons) * XP_PER_LESSON
    level = 1
    while xp >= xp_for_level(level + 1):
        level += 1
    title = next(name for floor, name in reversed(TITLES) if level >= floor)
    return Level(
        level=level,
        title=title,
        xp=xp,
        level_floor_xp=xp_for_level(level),
        next_level_xp=xp_for_level(level + 1),
    )
