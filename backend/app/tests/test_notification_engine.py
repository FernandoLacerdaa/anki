import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.llm.base import GenerationRequest
from app.db.base import Base
from app.tests.conftest import make_study_space
from app.db.models import Concept, ContentItem, ReviewState, User
from app.pipeline.notification.engine import generate_notification
from app.pipeline.notification.interactions import handle_interaction
from app.pipeline.student_model.service import record_review


class FakeAdaptiveLLM:
    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        return {
            "headline": "Gradient descent IS the chain rule, repeated",
            "blocks": [
                {"block_type": "intuition", "content": "Each step nudges you toward lower loss."},
                {"block_type": "analogy", "content": "Like feeling your way downhill in fog."},
            ],
            "grounding": "inferred",
        }


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture()
def user(db):
    u = User(email="t@t.com")
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture()
def space(db, user):
    """Teaching happens inside one Study Space; concepts below belong to this one."""
    return make_study_space(db, user.id, title="Optimization")


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    fake = FakeAdaptiveLLM()
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: fake)
    return fake


@pytest.mark.anyio
async def test_generate_notification_returns_none_with_no_concepts(db, user, space):
    assert await generate_notification(db, user.id, space.id) is None


@pytest.mark.anyio
async def test_generate_notification_produces_structured_reason(db, user, space):
    concept = Concept(user_id=user.id, document_id=space.id, name="Gradient Descent")
    db.add(concept)
    db.commit()

    notification = await generate_notification(db, user.id, space.id)
    assert notification is not None
    assert notification.status == "queued"

    import json

    reason = json.loads(notification.reason)
    assert "why_now" in reason
    assert "why_this" in reason
    assert "why_for_this_student" in reason
    assert reason["concept_name"] == "Gradient Descent"


@pytest.mark.anyio
async def test_removed_interactions_are_rejected(db, user, space):
    """Dismiss / Not relevant / Too easy / Too difficult / Save for later were all removed from the
    product. They must be rejected outright, not silently accepted — the vocabulary is the
    contract, and a stale client sending one should get an error rather than a no-op."""
    concept = Concept(user_id=user.id, document_id=space.id, name="C")
    db.add(concept)
    db.commit()
    notification = await generate_notification(db, user.id, space.id)

    for removed in ("dismiss", "not_relevant", "too_easy", "too_difficult", "save_for_later"):
        with pytest.raises(ValueError):
            await handle_interaction(db, user.id, notification.id, removed)


@pytest.mark.anyio
async def test_teach_me_more_creates_follow_up_notification_without_grading(db, user, space):
    concept = Concept(user_id=user.id, document_id=space.id, name="C")
    db.add(concept)
    db.commit()
    notification = await generate_notification(db, user.id, space.id)

    result = await handle_interaction(db, user.id, notification.id, "teach_me_more")
    assert result.follow_up_notification_id is not None
    assert result.follow_up_notification_id != notification.id

    rs = db.query(ReviewState).filter(ReviewState.user_id == user.id, ReviewState.concept_id == concept.id).first()
    assert rs.knowledge_state == "unknown"  # explain_more is engagement-only, no grading


@pytest.mark.anyio
async def test_show_another_analogy_creates_analogy_follow_up(db, user, space):
    concept = Concept(user_id=user.id, document_id=space.id, name="C")
    db.add(concept)
    db.commit()
    notification = await generate_notification(db, user.id, space.id)

    result = await handle_interaction(db, user.id, notification.id, "show_another_analogy")
    assert result.follow_up_notification_id is not None

    from app.db.models import ContentItem, NotificationQueueItem

    follow_up = db.get(NotificationQueueItem, result.follow_up_notification_id)
    follow_up_item = db.get(ContentItem, follow_up.content_item_id)
    assert follow_up_item.content_type == "analogy"


@pytest.mark.anyio
async def test_invalid_interaction_type_raises(db, user, space):
    concept = Concept(user_id=user.id, document_id=space.id, name="C")
    db.add(concept)
    db.commit()
    notification = await generate_notification(db, user.id, space.id)

    with pytest.raises(ValueError):
        await handle_interaction(db, user.id, notification.id, "not_a_real_interaction")


@pytest.mark.anyio
async def test_full_loop_closes_and_changes_future_orchestrator_decisions(db, user, space):
    """The literal continuous learning loop (Part 5): generate -> interact -> student model
    updates -> a second generate call reflects the updated state (this concept is no longer
    knowledge_state=unknown)."""
    concept = Concept(user_id=user.id, document_id=space.id, name="C")
    db.add(concept)
    db.commit()

    first = await generate_notification(db, user.id, space.id)
    # Grade the concept correct via the real review path (what POST /reviews does) — this is what
    # advances knowledge_state. The watch interactions no longer grade directly since "Too easy"
    # was removed (CORRECT.md Task 1); grading is the review contract's job, not an interaction's.
    first_item = db.get(ContentItem, first.content_item_id)
    record_review(db, user.id, concept.id, first_item.id, "knew_it", 500)

    rs = db.query(ReviewState).filter(ReviewState.user_id == user.id, ReviewState.concept_id == concept.id).first()
    assert rs.knowledge_state == "recognized"

    second = await generate_notification(db, user.id, space.id)
    assert second is not None
    import json

    assert json.loads(second.reason)["source"] != "new_concept"  # no longer "unknown" -> not new_concept anymore
