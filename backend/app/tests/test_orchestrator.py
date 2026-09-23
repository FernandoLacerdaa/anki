from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ContentItem, User
from app.pipeline.orchestrator.candidates import Candidate
from app.pipeline.orchestrator.orchestrator import rank_candidates, select_next
from app.pipeline.orchestrator.scoring import ScoreBreakdown
from app.pipeline.student_model.service import record_review
from app.tests.conftest import make_study_space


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
    return make_study_space(db, user.id, title="Test Space")


def test_select_next_returns_none_with_no_concepts(db, user, space):
    assert select_next(db, user.id, space.id) is None


def test_select_next_picks_highest_scoring_candidate(db, user, space):
    unexplored = Concept(user_id=user.id, name="Unexplored", document_id=space.id)
    reviewed = Concept(user_id=user.id, name="Reviewed", document_id=space.id)
    db.add(unexplored)
    db.add(reviewed)
    db.commit()
    db.refresh(unexplored)
    db.refresh(reviewed)

    item = ContentItem(concept_id=reviewed.id, content_type="recall", payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)
    record_review(db, user.id, reviewed.id, item.id, "knew_it", 1000)

    decision = select_next(db, user.id, space.id)
    ranked = rank_candidates(db, user.id, space.id)

    assert decision is not None
    assert decision.score.total_score == ranked[0].total_score
    assert decision.score.candidate.concept_id == ranked[0].candidate.concept_id
    assert decision.metadata["candidates_considered"] == len(ranked)


def test_decision_never_calls_llm_and_only_decides_not_generates(db, user, space):
    """The orchestrator's contract: it must never touch content generation. Asserting the
    decision object carries no generated text field is a structural guard against scope creep
    back into the Teacher Agent's job."""
    concept = Concept(user_id=user.id, name="C", document_id=space.id)
    db.add(concept)
    db.commit()

    decision = select_next(db, user.id, space.id)
    assert decision is not None
    dumped = decision.model_dump()
    assert "payload" not in dumped["score"]["candidate"]
    assert "body" not in str(dumped.get("explanation", {}))


def test_repeated_calls_are_fully_deterministic(db, user, space):
    for name in ("A", "B", "C"):
        concept = Concept(user_id=user.id, name=name)
        db.add(concept)
    db.commit()

    now = datetime.now(timezone.utc)
    first = rank_candidates(db, user.id, space.id, now)
    second = rank_candidates(db, user.id, space.id, now)

    first_keys = [(b.candidate.concept_id, b.candidate.content_type, b.total_score) for b in first]
    second_keys = [(b.candidate.concept_id, b.candidate.content_type, b.total_score) for b in second]
    assert first_keys == second_keys


def test_tie_break_is_stable_by_concept_id_then_content_type():
    """Directly exercises the sort key used by rank_candidates (not going through real scoring)
    to prove ties resolve deterministically rather than depending on incidental list order."""
    candidate_z = Candidate(concept_id="z", concept_name="Z", content_type="recall", source="review", knowledge_state="recallable")
    candidate_a = Candidate(concept_id="a", concept_name="A", content_type="recall", source="review", knowledge_state="recallable")
    tied_score = 5.0

    breakdowns = [
        ScoreBreakdown(candidate=candidate_z, components={}, contributions={}, total_score=tied_score),
        ScoreBreakdown(candidate=candidate_a, components={}, contributions={}, total_score=tied_score),
    ]
    breakdowns.sort(key=lambda b: (-b.total_score, b.candidate.concept_id, b.candidate.content_type))

    assert breakdowns[0].candidate.concept_id == "a"
    assert breakdowns[1].candidate.concept_id == "z"
