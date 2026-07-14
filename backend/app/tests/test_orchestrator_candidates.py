from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ContentItem, Misconception, ReviewState, User
from app.pipeline.orchestrator.candidates import generate_candidates
from app.pipeline.student_model.service import record_review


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


def _concept(db, user_id, name="C"):
    c = Concept(user_id=user_id, name=name)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def _content_item(db, concept_id, content_type):
    item = ContentItem(concept_id=concept_id, content_type=content_type, payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def test_no_concepts_yields_no_candidates(db, user):
    now = datetime.now(timezone.utc)
    assert generate_candidates(db, user.id, now) == []


def test_never_reviewed_concept_yields_only_new_concept_candidate(db, user):
    concept = _concept(db, user.id)
    now = datetime.now(timezone.utc)
    candidates = generate_candidates(db, user.id, now)
    assert len(candidates) == 1
    assert candidates[0].source == "new_concept"
    assert candidates[0].content_type == "recall"
    assert candidates[0].concept_id == concept.id


def test_recognized_state_yields_analogy_candidate(db, user):
    concept = _concept(db, user.id)
    recall = _content_item(db, concept.id, "recall")
    now = datetime.now(timezone.utc)
    record_review(db, user.id, concept.id, recall.id, "knew_it", 1000, now=now)

    candidates = generate_candidates(db, user.id, now + timedelta(seconds=1))
    sources = {c.source for c in candidates}
    assert "analogy" in sources


def test_review_candidate_absent_until_due(db, user):
    concept = _concept(db, user.id)
    recall = _content_item(db, concept.id, "recall")
    now = datetime.now(timezone.utc)
    record_review(db, user.id, concept.id, recall.id, "knew_it", 1000, now=now)

    # right after review, not due yet
    candidates_now = generate_candidates(db, user.id, now + timedelta(seconds=1))
    assert not any(c.source == "review" for c in candidates_now)

    # far enough in the future, due again
    candidates_later = generate_candidates(db, user.id, now + timedelta(days=30))
    assert any(c.source == "review" for c in candidates_later)


def test_understood_state_with_understood_neighbor_yields_connection_candidate(db, user):
    concept = _concept(db, user.id, "A")
    neighbor = _concept(db, user.id, "B")
    db.add(ConceptEdge(from_concept_id=concept.id, to_concept_id=neighbor.id, relation_type="sibling"))
    db.commit()

    # bring neighbor to "understood"
    n_recall = _content_item(db, neighbor.id, "recall")
    n_why = _content_item(db, neighbor.id, "why_question")
    record_review(db, user.id, neighbor.id, n_recall.id, "knew_it", 1000)
    record_review(db, user.id, neighbor.id, n_recall.id, "knew_it", 1000)
    record_review(db, user.id, neighbor.id, n_why.id, "knew_it", 1000)

    # bring concept to "understood"
    recall = _content_item(db, concept.id, "recall")
    why = _content_item(db, concept.id, "why_question")
    record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    record_review(db, user.id, concept.id, why.id, "knew_it", 1000)

    now = datetime.now(timezone.utc)
    candidates = generate_candidates(db, user.id, now)
    concept_candidates = [c for c in candidates if c.concept_id == concept.id]
    assert any(c.source == "connection" for c in concept_candidates)


def test_misconception_pressure_yields_correction_candidate(db, user):
    concept = _concept(db, user.id)
    recall = _content_item(db, concept.id, "recall")
    # misconception_pressure is recomputed from the DB as of each review event, so it must
    # exist before the review that's meant to reflect it — not added afterward with no
    # subsequent event to trigger a refresh.
    db.add(Misconception(user_id=user.id, concept_id=concept.id, description="wrong belief"))
    db.commit()
    record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)

    now = datetime.now(timezone.utc)
    candidates = generate_candidates(db, user.id, now)
    assert any(c.source == "misconception_correction" and c.content_type == "common_mistake" for c in candidates)


def test_connected_state_yields_challenge_candidate(db, user):
    concept = _concept(db, user.id)
    rs = ReviewState(
        user_id=user.id,
        concept_id=concept.id,
        knowledge_state="connected",
        retrievability=0.9,
        mastery=0.5,
    )
    db.add(rs)
    db.commit()

    now = datetime.now(timezone.utc)
    candidates = generate_candidates(db, user.id, now)
    assert any(c.source == "challenge" for c in candidates)
