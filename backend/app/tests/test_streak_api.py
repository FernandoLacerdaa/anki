"""The streak endpoint: real learning history in, local-calendar streak out."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.db.models import Concept, ContentItem, ReviewLog, User
from app.tests.conftest import make_study_space


def _seed_logs(client, timestamps):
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
    for ts in timestamps:
        db.add(ReviewLog(user_id=user.id, concept_id=concept.id, content_item_id=item.id, response_type="teach_me_more", created_at=ts))
    db.commit()
    db.close()


def test_no_activity_is_a_zero_streak(client):
    body = client.get("/api/v1/streak").json()
    assert body["current"] == 0
    assert len(body["days"]) == 35


def test_counts_consecutive_study_days(client):
    now = datetime.now(timezone.utc)
    _seed_logs(client, [now - timedelta(days=2), now - timedelta(days=1), now])
    body = client.get("/api/v1/streak?tz=UTC").json()
    assert body["current"] == 3
    assert body["studied_today"] is True


def test_days_end_at_local_midnight_not_utc(client):
    """A late-evening session in São Paulo (UTC-3) is stored as the NEXT day in UTC. Cut in UTC it
    would look like a different day; cut in the student's zone it is the same evening."""
    zone = ZoneInfo("America/Sao_Paulo")
    today_local = datetime.now(zone).replace(hour=12, minute=0, second=0, microsecond=0)
    yesterday_late = (today_local - timedelta(days=1)).replace(hour=23, minute=30)

    _seed_logs(client, [yesterday_late.astimezone(timezone.utc), today_local.astimezone(timezone.utc)])

    local = client.get("/api/v1/streak?tz=America/Sao_Paulo").json()
    assert local["current"] == 2, "yesterday's 23:30 session should count for yesterday, locally"


def test_an_unknown_timezone_degrades_to_utc_instead_of_failing(client):
    response = client.get("/api/v1/streak?tz=Not/AZone")
    assert response.status_code == 200
    assert response.json()["timezone"] == "UTC"


def test_the_streak_never_reaches_the_learning_pipeline(client):
    """A long streak is not evidence of understanding. If the pipeline ever reads it, the app has
    started teaching to the habit instead of the subject."""
    import pathlib

    import re

    # Matched on the IMPORT, not the word. "Engagement signal" is existing student-model vocabulary
    # for an ungraded interaction, so a text search for it flags innocent files; what must never
    # happen is the pipeline actually depending on the streak code.
    forbidden = re.compile(r"^\s*(from|import)\s+app\.engagement\b", re.MULTILINE)
    pipeline = pathlib.Path(__file__).resolve().parents[1] / "pipeline"
    offenders = [str(p.relative_to(pipeline)) for p in pipeline.rglob("*.py") if forbidden.search(p.read_text())]
    assert offenders == [], f"the learning pipeline imports the streak: {offenders}"
