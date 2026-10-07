"""Levels and achievements — the parts of the game layer that only ever go up."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.db.models import Concept, ContentItem, ReviewLog, User
from app.engagement.achievements import ACHIEVEMENTS, EngagementStats, evaluate
from app.engagement.history import History, build_stats
from app.engagement.levels import compute_level, xp_for_level
from app.tests.conftest import make_study_space

SP = ZoneInfo("America/Sao_Paulo")


# --- Levels ----------------------------------------------------------------------------------------

def test_a_new_student_is_level_one():
    level = compute_level(0)
    assert (level.level, level.title, level.xp, level.progress) == (1, "Curious", 0, 0.0)


def test_a_first_session_levels_you_up():
    assert compute_level(5).level == 2  # 50 XP


def test_each_level_costs_more_than_the_last():
    gaps = [xp_for_level(l + 1) - xp_for_level(l) for l in range(1, 20)]
    assert gaps == sorted(gaps) and len(set(gaps)) == len(gaps)


def test_titles_follow_levels():
    assert compute_level(50).title == "Student"  # 500 XP = level 5


# --- Stats -----------------------------------------------------------------------------------------

def _t(day: int, hour: int) -> datetime:
    return datetime(2026, 10, day, hour, 0, tzinfo=SP)


def test_early_bird_night_owl_and_best_day():
    stats = build_stats(History([_t(5, 7), _t(5, 9), _t(5, 10), _t(6, 23)]), 0, 0, daily_goal=3)
    assert stats.early_bird == 1
    assert stats.night_owl == 1
    assert stats.best_day_lessons == 3
    assert stats.goal_days == 1


def test_a_perfect_week_is_monday_to_sunday():
    monday = datetime(2026, 10, 5, 12, tzinfo=SP)  # 2026-10-05 is a Monday
    full = [monday + timedelta(days=i) for i in range(7)]
    assert build_stats(History(full), 0, 0, 3).perfect_weeks == 1
    assert build_stats(History(full[:6]), 0, 0, 3).perfect_weeks == 0


def test_a_comeback_is_returning_after_a_week_away():
    assert build_stats(History([_t(1, 12), _t(9, 12)]), 0, 0, 3).comebacks == 1
    assert build_stats(History([_t(1, 12), _t(7, 12)]), 0, 0, 3).comebacks == 0


# --- Achievements (pure) ---------------------------------------------------------------------------

def test_locked_achievements_show_progress_toward_them():
    statuses = {s.definition.key: s for s in evaluate(EngagementStats(total_lessons=10))}
    assert statuses["first_lesson"].earned
    assert not statuses["lessons_25"].earned
    assert statuses["lessons_25"].progress == 0.4


def test_most_achievements_reward_learning_not_presence():
    """Badges for doing the core thing retain better than badges for showing up."""
    learning = [a for a in ACHIEVEMENTS if a.category == "learning"]
    assert len(learning) >= len(ACHIEVEMENTS) / 3


# --- Achievements API ------------------------------------------------------------------------------

def _seed_lessons(client, n: int):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    space = make_study_space(db, user.id, title="Probability")
    concept = Concept(user_id=user.id, document_id=space.id, name="Random Variables")
    db.add(concept)
    db.commit()
    db.refresh(concept)
    now = datetime.now(timezone.utc)
    for i in range(n):
        item = ContentItem(concept_id=concept.id, content_type="recall", payload="{}")
        db.add(item)
        db.commit()
        db.refresh(item)
        db.add(ReviewLog(user_id=user.id, concept_id=concept.id, content_item_id=item.id, response_type="teach_me_more", created_at=now))
    db.commit()
    db.close()


def test_an_earned_achievement_is_new_until_celebrated(client):
    _seed_lessons(client, 1)
    body = client.get("/api/v1/achievements").json()
    first = next(a for a in body["achievements"] if a["key"] == "first_lesson")
    assert first["unlocked"] and first["new"]
    assert body["new_count"] >= 1

    assert client.post("/api/v1/achievements/seen").status_code == 204
    again = client.get("/api/v1/achievements").json()
    assert next(a for a in again["achievements"] if a["key"] == "first_lesson")["new"] is False
    assert again["new_count"] == 0


def test_repeated_taps_on_one_card_are_one_lesson(client):
    """XP and the daily goal must not be farmable by tapping the same card over and over."""
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    space = make_study_space(db, user.id, title="Probability")
    concept = Concept(user_id=user.id, document_id=space.id, name="Random Variables")
    db.add(concept)
    db.commit()
    db.refresh(concept)
    item = ContentItem(concept_id=concept.id, content_type="recall", payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)
    for _ in range(5):
        db.add(ReviewLog(user_id=user.id, concept_id=concept.id, content_item_id=item.id, response_type="show_another_analogy"))
    db.commit()
    db.close()

    body = client.get("/api/v1/streak").json()
    assert body["today_lessons"] == 1
    assert body["level"]["xp"] == 10


def test_the_daily_goal_only_accepts_presets(client):
    assert client.put("/api/v1/streak/goal", json={"daily_goal": 5}).status_code == 200
    assert client.get("/api/v1/streak").json()["daily_goal"] == 5
    assert client.get("/api/v1/streak").json()["daily_goal_label"] == "Serious"
    assert client.put("/api/v1/streak/goal", json={"daily_goal": 7}).status_code == 422


def test_streak_response_carries_the_whole_card(client):
    _seed_lessons(client, 3)
    body = client.get("/api/v1/streak?tz=UTC").json()
    assert body["current"] == 1
    assert body["flame"] == "ember"
    assert body["today_lessons"] == 3 and body["goal_met_today"] is True
    assert body["level"]["level"] == 1 and body["level"]["xp"] == 30
