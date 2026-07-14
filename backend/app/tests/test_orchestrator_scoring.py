from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ContentItem, ReviewState, User
from app.pipeline.orchestrator.candidates import Candidate
from app.pipeline.orchestrator.scoring import ScoringWeights, score_candidate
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


def test_novelty_decays_with_repeated_exposure(db, user):
    concept = _concept(db, user.id)
    item = ContentItem(concept_id=concept.id, content_type="recall", payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)

    now = datetime.now(timezone.utc)
    candidate = Candidate(concept_id=concept.id, concept_name="C", content_type="recall", source="review", knowledge_state="recognized")

    breakdown_before_any = score_candidate(db, user.id, candidate, now, cognitive_load=0.0)
    assert breakdown_before_any.components["novelty"] == 1.0

    record_review(db, user.id, concept.id, item.id, "knew_it", 1000, now=now)
    breakdown_after_one = score_candidate(db, user.id, candidate, now, cognitive_load=0.0)
    assert breakdown_after_one.components["novelty"] == pytest.approx(0.5)

    record_review(db, user.id, concept.id, item.id, "knew_it", 1000, now=now + timedelta(minutes=20))
    breakdown_after_two = score_candidate(db, user.id, candidate, now, cognitive_load=0.0)
    assert breakdown_after_two.components["novelty"] == pytest.approx(1 / 3)


def test_retention_benefit_is_inverse_of_retrievability(db, user):
    concept = _concept(db, user.id)
    db.add(ReviewState(user_id=user.id, concept_id=concept.id, retrievability=0.2, knowledge_state="recallable"))
    db.commit()

    candidate = Candidate(concept_id=concept.id, concept_name="C", content_type="recall", source="review", knowledge_state="recallable")
    breakdown = score_candidate(db, user.id, candidate, datetime.now(timezone.utc), cognitive_load=0.0)
    assert breakdown.components["retention_benefit"] == pytest.approx(0.8)


def test_transfer_potential_is_gap_to_target(db, user):
    concept = _concept(db, user.id)
    db.add(ReviewState(user_id=user.id, concept_id=concept.id, transfer_ability=0.3, knowledge_state="connected"))
    db.commit()

    candidate = Candidate(concept_id=concept.id, concept_name="C", content_type="challenge", source="challenge", knowledge_state="connected")
    breakdown = score_candidate(db, user.id, candidate, datetime.now(timezone.utc), cognitive_load=0.0)
    assert breakdown.components["transfer_potential"] == pytest.approx(0.7)


def test_current_mastery_component_is_gap_not_raw_mastery(db, user):
    concept = _concept(db, user.id)
    db.add(ReviewState(user_id=user.id, concept_id=concept.id, mastery=0.9, knowledge_state="mastered"))
    db.commit()

    candidate = Candidate(concept_id=concept.id, concept_name="C", content_type="recall", source="review", knowledge_state="mastered")
    breakdown = score_candidate(db, user.id, candidate, datetime.now(timezone.utc), cognitive_load=0.0)
    assert breakdown.components["current_mastery"] == pytest.approx(0.1)


def test_cognitive_load_contributes_negatively(db, user):
    concept = _concept(db, user.id)
    db.add(ReviewState(user_id=user.id, concept_id=concept.id, knowledge_state="recallable"))
    db.commit()

    candidate = Candidate(concept_id=concept.id, concept_name="C", content_type="recall", source="review", knowledge_state="recallable")
    low_load = score_candidate(db, user.id, candidate, datetime.now(timezone.utc), cognitive_load=0.1)
    high_load = score_candidate(db, user.id, candidate, datetime.now(timezone.utc), cognitive_load=0.9)

    assert low_load.contributions["cognitive_load"] < 0
    assert high_load.contributions["cognitive_load"] < low_load.contributions["cognitive_load"]
    assert high_load.total_score < low_load.total_score


def test_expected_learning_gain_reflects_graph_centrality(db, user):
    isolated = _concept(db, user.id, "Isolated")
    connected_a = _concept(db, user.id, "A")
    connected_b = _concept(db, user.id, "B")
    db.add(ConceptEdge(from_concept_id=connected_a.id, to_concept_id=connected_b.id, relation_type="sibling"))
    db.commit()

    now = datetime.now(timezone.utc)
    isolated_candidate = Candidate(concept_id=isolated.id, concept_name="Isolated", content_type="recall", source="new_concept", knowledge_state="unknown")
    connected_candidate = Candidate(concept_id=connected_a.id, concept_name="A", content_type="recall", source="new_concept", knowledge_state="unknown")

    isolated_score = score_candidate(db, user.id, isolated_candidate, now, cognitive_load=0.0)
    connected_score = score_candidate(db, user.id, connected_candidate, now, cognitive_load=0.0)

    assert connected_score.components["expected_learning_gain"] > isolated_score.components["expected_learning_gain"]


def test_time_since_last_interaction_caps_at_one(db, user):
    concept = _concept(db, user.id)
    long_ago = datetime.now(timezone.utc) - timedelta(days=400)
    db.add(ReviewState(user_id=user.id, concept_id=concept.id, knowledge_state="recallable", last_reviewed_at=long_ago))
    db.commit()

    candidate = Candidate(concept_id=concept.id, concept_name="C", content_type="recall", source="review", knowledge_state="recallable")
    breakdown = score_candidate(db, user.id, candidate, datetime.now(timezone.utc), cognitive_load=0.0)
    assert breakdown.components["time_since_last_interaction"] == 1.0


def test_knowledge_state_prioritizes_earlier_states(db, user):
    early = _concept(db, user.id, "Early")
    late = _concept(db, user.id, "Late")
    now = datetime.now(timezone.utc)

    early_candidate = Candidate(concept_id=early.id, concept_name="Early", content_type="recall", source="new_concept", knowledge_state="unknown")
    late_candidate = Candidate(concept_id=late.id, concept_name="Late", content_type="recall", source="review", knowledge_state="mastered")

    early_score = score_candidate(db, user.id, early_candidate, now, cognitive_load=0.0)
    late_score = score_candidate(db, user.id, late_candidate, now, cognitive_load=0.0)

    assert early_score.components["knowledge_state"] > late_score.components["knowledge_state"]


def test_weights_are_visible_and_override_total_score(db, user):
    concept = _concept(db, user.id)
    db.add(ReviewState(user_id=user.id, concept_id=concept.id, knowledge_state="recallable", curiosity=0.9))
    db.commit()

    candidate = Candidate(concept_id=concept.id, concept_name="C", content_type="recall", source="review", knowledge_state="recallable")
    now = datetime.now(timezone.utc)

    default_breakdown = score_candidate(db, user.id, candidate, now, cognitive_load=0.0)
    boosted_curiosity = ScoringWeights(curiosity=10.0)
    boosted_breakdown = score_candidate(db, user.id, candidate, now, weights=boosted_curiosity, cognitive_load=0.0)

    assert boosted_breakdown.contributions["curiosity"] == pytest.approx(default_breakdown.contributions["curiosity"] * 10)
    assert boosted_breakdown.total_score > default_breakdown.total_score
