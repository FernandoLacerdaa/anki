"""The streak engine. Pure function, so every rule is checked in isolation against a fixed calendar."""

from datetime import date, timedelta

from app.engagement.streak import MAX_REST_DAYS, STRIP_DAYS, compute_streak

TODAY = date(2026, 10, 4)


def days_ago(n: int) -> date:
    return TODAY - timedelta(days=n)


def studied(*offsets: int, count: int = 1) -> dict[date, int]:
    """History with one interaction on each of the given days-ago."""
    return {days_ago(n): count for n in offsets}


def test_no_history_is_a_zero_streak():
    s = compute_streak({}, TODAY)
    assert s.current == 0 and s.longest == 0 and not s.studied_today
    assert len(s.days) == STRIP_DAYS
    assert all(c.state in ("before", "today") for c in s.days)


def test_consecutive_days_ending_today():
    s = compute_streak(studied(2, 1, 0), TODAY)
    assert s.current == 3
    assert s.studied_today


def test_today_not_yet_studied_does_not_break_the_streak():
    """Until today is over the student can still study — it's at risk, not missed."""
    s = compute_streak(studied(3, 2, 1), TODAY)
    assert s.current == 3
    assert not s.studied_today
    assert s.days[-1].state == "today"


def test_a_missed_day_with_no_rest_days_breaks_the_streak():
    s = compute_streak(studied(5, 4, 3, 1, 0), TODAY)  # day 2 missed
    assert s.current == 2
    assert s.longest == 3


def test_seven_study_days_earn_a_rest_day_that_saves_the_streak():
    history = studied(9, 8, 7, 6, 5, 4, 3, 1, 0)  # 7 days, then day 2 missed, then 2 more
    s = compute_streak(history, TODAY)
    assert s.current == 9  # the rested day kept it alive but did not count as a study day
    assert [c.state for c in s.days if c.day == days_ago(2)] == ["rested"]
    assert s.rest_days == 0  # spent


def test_rest_days_are_capped():
    """Two beat one, three were no better than two — so slack has a ceiling."""
    s = compute_streak(studied(*range(30)), TODAY)
    assert s.rest_days == MAX_REST_DAYS
    assert s.next_rest_day_in == 0  # nothing more to earn while capped


def test_two_held_rest_days_cover_two_missed_days_in_a_row():
    history = studied(*range(17, 3, -1))  # 14 study days -> 2 rest days
    history.update(studied(1, 0))  # days 3 and 2 missed, then back
    s = compute_streak(history, TODAY)
    assert s.current == 16
    assert s.rest_days == 0


def test_rest_days_are_not_spent_when_there_is_no_streak_to_protect():
    history = studied(*range(20, 13, -1))  # 7 days: earns a rest day
    # days 13..1 missed: the first miss spends the rest day, the second breaks it, and every miss
    # after that must not "consume" anything — there is nothing left to protect.
    history.update(studied(0))
    s = compute_streak(history, TODAY)
    assert s.current == 1
    # 7, not 8: the rest day kept the streak alive for one more day but a rested day never ADDS
    # to the count — only studying does. Otherwise rest days would be worth as much as studying.
    assert s.longest == 7
    assert s.rest_days == 0


def test_a_break_resets_rest_days():
    """Rest days protect a streak; once it is gone, the next one earns its own."""
    history = studied(*range(30, 16, -1))  # 14 days -> 2 rest days held
    # 3 days missed in a row: two spent, the third breaks it.
    history.update(studied(*range(13, -1, -1)))
    s = compute_streak(history, TODAY)
    assert s.longest >= 14
    assert s.current == 14
    assert s.rest_days == MAX_REST_DAYS  # re-earned from scratch over the new 14 days


def test_longest_survives_a_break():
    history = studied(*range(40, 20, -1))  # 20-day run
    history.update(studied(1, 0))
    s = compute_streak(history, TODAY)
    assert s.current == 2
    assert s.longest == 20


def test_milestones():
    s = compute_streak(studied(*range(8)), TODAY)  # 8 days
    assert s.last_milestone == 7
    assert s.next_milestone == 14


def test_next_rest_day_counts_down():
    s = compute_streak(studied(2, 1, 0), TODAY)
    assert s.next_rest_day_in == 4


def test_strip_is_five_weeks_ending_today_with_intensity():
    history = {days_ago(0): 5, days_ago(1): 1}
    s = compute_streak(history, TODAY)
    assert len(s.days) == STRIP_DAYS
    assert s.days[-1].day == TODAY and s.days[-1].count == 5
    assert s.days[0].day == days_ago(STRIP_DAYS - 1)


def test_days_before_the_first_study_day_are_not_misses():
    """Someone who started a week ago hasn't 'missed' the four weeks before they found the app."""
    s = compute_streak(studied(3, 2, 1, 0), TODAY)
    assert {c.state for c in s.days[:-4]} == {"before"}


def test_future_activity_is_ignored():
    """A clock skew can't inflate a streak."""
    s = compute_streak({TODAY + timedelta(days=1): 3}, TODAY)
    assert s.current == 0


# --- Streak repair --------------------------------------------------------------------------------

from app.engagement.streak import REPAIR_LESSONS, flame_tier  # noqa: E402


def test_a_missed_day_is_earned_back_by_the_next_days_repair_lessons():
    history = studied(5, 4, 3)  # a 3-day streak
    history[days_ago(1)] = REPAIR_LESSONS  # day 2 missed, day 1 repaired it
    history[days_ago(0)] = 1
    s = compute_streak(history, TODAY)
    assert s.current == 5  # 3 + (repaired day doesn't count) + day 1 + today
    assert [c.state for c in s.days if c.day == days_ago(2)] == ["repaired"]
    assert s.repairs_used == 1


def test_one_lesson_is_not_enough_to_repair():
    history = studied(5, 4, 3, 1)  # day 2 missed, day 1 only one lesson
    s = compute_streak(history, TODAY)
    assert s.current == 1  # day 1 started a new streak; today not yet studied
    assert s.repair is None  # the repair window has passed


def test_repair_is_offered_today_when_yesterday_broke_the_streak():
    """The churn moment. The streak is shown honestly as broken, with what can be won back."""
    s = compute_streak(studied(4, 3, 2), TODAY)  # yesterday (1) missed, today untouched
    assert s.current == 0
    assert s.repair is not None
    assert (s.repair.at_stake, s.repair.needed, s.repair.done) == (3, REPAIR_LESSONS, 0)


def test_a_partial_repair_counts_today_honestly():
    """One lesson today is a 1-day streak — not the old streak plus one — until the repair is done."""
    history = studied(4, 3, 2)
    history[TODAY] = 1
    s = compute_streak(history, TODAY)
    assert s.current == 1
    assert s.repair.done == 1


def test_completing_the_repair_today_restores_the_streak():
    history = studied(4, 3, 2)
    history[TODAY] = REPAIR_LESSONS
    s = compute_streak(history, TODAY)
    assert s.current == 4  # 3 restored + today
    assert s.repair is None


def test_two_missed_days_cannot_be_repaired():
    s = compute_streak(studied(5, 4, 3), TODAY)  # days 2 and 1 both missed
    assert s.current == 0
    assert s.repair is None


def test_rest_days_are_spent_before_a_repair_is_asked_for():
    history = studied(*range(10, 2, -1))  # 8 days -> one rest day earned
    s = compute_streak(history, TODAY)  # days 2 and 1 missed: rest covers day 2, day 1 is repairable today
    assert s.rest_days == 0
    assert s.repair is not None and s.repair.at_stake == 8


# --- Daily goal ------------------------------------------------------------------------------------

def test_the_daily_goal_is_separate_from_the_streak():
    """An ambitious goal must never cost a streak: one lesson keeps it, the goal fills the ring."""
    s = compute_streak({TODAY: 2}, TODAY, daily_goal=5)
    assert s.current == 1
    assert s.today_lessons == 2
    assert not s.goal_met_today
    assert compute_streak({TODAY: 5}, TODAY, daily_goal=5).goal_met_today


# --- Flame -----------------------------------------------------------------------------------------

def test_the_flame_evolves_at_the_milestones():
    assert [flame_tier(n) for n in (0, 1, 6, 7, 29, 30, 99, 100)] == [
        "out", "ember", "ember", "blaze", "blaze", "gold", "gold", "legend",
    ]
