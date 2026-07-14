from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ContentItem, User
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
def user_and_concept(db):
    user = User(email="t@t.com")
    db.add(user)
    db.commit()
    db.refresh(user)

    concept = Concept(user_id=user.id, name="Gradient Descent")
    db.add(concept)
    db.commit()
    db.refresh(concept)
    return user, concept


def _make_content_item(db, concept_id: str, content_type: str) -> ContentItem:
    item = ContentItem(concept_id=concept_id, content_type=content_type, payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def test_progression_from_unknown_to_understood(db, user_and_concept):
    user, concept = user_and_concept
    recall = _make_content_item(db, concept.id, "recall")
    why = _make_content_item(db, concept.id, "why_question")

    rs = record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    assert rs.knowledge_state == "recognized"

    rs = record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    assert rs.knowledge_state == "recallable"
    assert rs.reps == 2

    rs = record_review(db, user.id, concept.id, why.id, "knew_it", 2000)
    assert rs.knowledge_state == "understood"
    assert rs.mental_model_maturity == 1.0  # both attempted content_types (recall, why_question) correct


def test_connection_progresses_to_connected_state(db, user_and_concept):
    user, concept = user_and_concept
    other = Concept(user_id=user.id, name="Chain Rule")
    db.add(other)
    db.commit()
    db.refresh(other)

    # give `other` an understood+ state so concept can reach "connected" through it
    db.add(
        ConceptEdge(from_concept_id=concept.id, to_concept_id=other.id, relation_type="prerequisite")
    )
    db.commit()

    recall_other = _make_content_item(db, other.id, "recall")
    why_other = _make_content_item(db, other.id, "why_question")
    record_review(db, user.id, other.id, recall_other.id, "knew_it", 1000)
    record_review(db, user.id, other.id, recall_other.id, "knew_it", 1000)
    other_state = record_review(db, user.id, other.id, why_other.id, "knew_it", 1000)
    assert other_state.knowledge_state == "understood"

    # bring `concept` itself to "understood"
    recall = _make_content_item(db, concept.id, "recall")
    why = _make_content_item(db, concept.id, "why_question")
    connection = _make_content_item(db, concept.id, "connection")
    record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    concept_state = record_review(db, user.id, concept.id, why.id, "knew_it", 1000)
    assert concept_state.knowledge_state == "understood"

    concept_state = record_review(db, user.id, concept.id, connection.id, "knew_it", 1000)
    assert concept_state.knowledge_state == "connected"


def test_decay_to_forgotten_and_recovery_over_simulated_time(db, user_and_concept):
    user, concept = user_and_concept
    recall = _make_content_item(db, concept.id, "recall")

    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rs = record_review(db, user.id, concept.id, recall.id, "knew_it", 1000, now=t0)
    assert rs.knowledge_state == "recognized"
    # past the default learning-step window (10 min) so the card exits Learning into steady Review state
    rs = record_review(db, user.id, concept.id, recall.id, "knew_it", 1000, now=t0 + timedelta(minutes=15))
    assert rs.knowledge_state == "recallable"

    # jump far into the future — pre-review retrievability (from the OLD stability, at this
    # timestamp) should have decayed well below the forget threshold. FSRS's forgetting curve
    # is a mild power law, not a steep exponential, so a low-stability card genuinely takes this
    # long in absolute terms to cross a 0.3 retrievability threshold — this is real FSRS math,
    # not an artifact of the test. A wrong answer at this point reveals it as "forgotten"; a
    # right answer would instead show "recovered" directly (the whole point of using pre-review
    # retrievability instead of the post-review value).
    far_future = t0 + timedelta(days=8000)
    rs = record_review(db, user.id, concept.id, recall.id, "didnt_know", None, now=far_future)
    assert rs.knowledge_state == "forgotten"

    # answering correctly again after being forgotten -> recovered
    rs = record_review(db, user.id, concept.id, recall.id, "knew_it", 1000, now=far_future + timedelta(minutes=1))
    assert rs.knowledge_state == "recovered"


def test_engagement_only_response_is_logged_but_does_not_grade_or_change_state(db, user_and_concept):
    user, concept = user_and_concept
    recall = _make_content_item(db, concept.id, "recall")

    rs = record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    assert rs.knowledge_state == "recognized"
    stability_before = rs.stability

    rs = record_review(db, user.id, concept.id, recall.id, "interesting", None)
    assert rs.knowledge_state == "recognized"  # unchanged
    assert rs.stability == stability_before  # FSRS untouched
    assert rs.curiosity > 0  # but the engagement signal itself is recorded


def test_misconception_pressure_reflected_in_review_state(db, user_and_concept):
    from app.db.models import Misconception

    user, concept = user_and_concept
    recall = _make_content_item(db, concept.id, "recall")
    db.add(Misconception(user_id=user.id, concept_id=concept.id, description="thinks X"))
    db.commit()

    rs = record_review(db, user.id, concept.id, recall.id, "knew_it", 1000)
    assert rs.misconception_pressure == 1
    assert rs.misconceived is True
