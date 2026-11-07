"""One Study Space = one coherent learning world (NEW_STRUCTURE.MD §25).

These tests exist to make cross-subject bleed a test failure rather than a code review question.
Every one of them describes a way the old global-knowledge-graph architecture could let one
subject influence another: a Probability upload showing up in a Linear Algebra session, mastery
earned in one space moving a needle in the other, a deletion taking a neighbour's data with it.

They are deliberately written against the seams a future change is most likely to widen — the
orchestrator's candidate pool, the API boundary, the student model, deletion, and the background
jobs — rather than against a single function.
"""

import asyncio

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ContentItem, ExpansionOpportunity, ReviewState, User
from app.pipeline.orchestrator.candidates import generate_candidates
from app.pipeline.orchestrator.orchestrator import rank_candidates, select_next
from app.pipeline.student_model.service import record_review
from app.tests.conftest import make_study_space, mark_active

from datetime import datetime, timezone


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
def two_spaces(db, user):
    """Two unrelated subjects, each with one concept — the canonical shape of the problem."""
    probability = make_study_space(db, user.id, title="Probability")
    algebra = make_study_space(db, user.id, title="Linear Algebra")

    rv = Concept(user_id=user.id, document_id=probability.id, name="Random Variables")
    eigen = Concept(user_id=user.id, document_id=algebra.id, name="Eigenvectors")
    db.add_all([rv, eigen])
    db.commit()
    db.refresh(rv)
    db.refresh(eigen)
    return probability, algebra, rv, eigen


def _content_item(db, concept_id, content_type="recall"):
    item = ContentItem(concept_id=concept_id, content_type=content_type, payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


# --- Concept isolation -------------------------------------------------------------------------

def test_a_concept_from_one_space_is_never_a_candidate_in_another(db, user, two_spaces):
    probability, algebra, rv, eigen = two_spaces
    now = datetime.now(timezone.utc)

    probability_ids = {c.concept_id for c in generate_candidates(db, user.id, now, probability.id)}
    algebra_ids = {c.concept_id for c in generate_candidates(db, user.id, now, algebra.id)}

    assert probability_ids == {rv.id}
    assert algebra_ids == {eigen.id}
    assert probability_ids.isdisjoint(algebra_ids)


def test_the_orchestrator_cannot_be_asked_an_unscoped_question(db, user):
    """The boundary is enforced by the signature, not by remembering to pass an argument."""
    with pytest.raises(TypeError):
        generate_candidates(db, user.id, datetime.now(timezone.utc))  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        select_next(db, user.id)  # type: ignore[call-arg]


# --- Student model isolation -------------------------------------------------------------------

def test_progress_in_one_space_does_not_change_mastery_in_another(db, user, two_spaces):
    probability, algebra, rv, eigen = two_spaces

    item = _content_item(db, rv.id)
    record_review(db, user.id, rv.id, item.id, "knew_it", 1200)
    db.commit()

    probability_state = db.query(ReviewState).filter(ReviewState.concept_id == rv.id).one()
    algebra_state = db.query(ReviewState).filter(ReviewState.concept_id == eigen.id).one_or_none()

    assert probability_state.mastery > 0
    assert algebra_state is None, "reviewing Probability created student-model state in Linear Algebra"


def test_a_reviewed_concept_still_only_ranks_inside_its_own_space(db, user, two_spaces):
    probability, algebra, rv, eigen = two_spaces
    item = _content_item(db, rv.id)
    record_review(db, user.id, rv.id, item.id, "knew_it", 1200)
    db.commit()

    algebra_ranked = rank_candidates(db, user.id, algebra.id)
    assert {b.candidate.concept_id for b in algebra_ranked} == {eigen.id}


# --- Teacher context isolation -----------------------------------------------------------------

def test_a_concepts_neighbours_never_span_two_spaces(db, user, two_spaces):
    """The Teacher Agent builds context from a concept's edges, so an edge is the one structure
    that could smuggle another subject into a lesson. Edges are only ever created within a single
    document's ingestion, and this pins that."""
    probability, algebra, rv, eigen = two_spaces
    db.add(ConceptEdge(from_concept_id=rv.id, to_concept_id=eigen.id, relation_type="related"))
    db.commit()

    # Even with a hand-written cross-space edge in the table, the orchestrator's candidate pool —
    # which is what feeds the Teacher Agent — stays scoped.
    ranked = rank_candidates(db, user.id, probability.id)
    assert {b.candidate.concept_id for b in ranked} == {rv.id}


# --- Opportunity isolation ---------------------------------------------------------------------

def test_expansions_belong_to_exactly_one_space(db, user, two_spaces):
    probability, algebra, rv, eigen = two_spaces
    db.add(
        ExpansionOpportunity(
            concept_id=rv.id,
            expansion_type="hidden_intuition",
            title="t",
            insight="i",
            teaching_angle="a",
            educational_value=0.9,
            difficulty="beginner",
            status="pending",
        )
    )
    db.commit()

    algebra_expansions = (
        db.query(ExpansionOpportunity)
        .join(Concept, ExpansionOpportunity.concept_id == Concept.id)
        .filter(Concept.document_id == algebra.id)
        .all()
    )
    assert algebra_expansions == []


# --- Deletion isolation ------------------------------------------------------------------------

def test_deleting_one_space_leaves_the_other_intact(client):
    """Full-stack: deletion runs on a worker thread with its own session, so this goes through the
    API rather than calling the purge directly."""
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)

    probability = make_study_space(db, user.id, title="Probability")
    algebra = make_study_space(db, user.id, title="Linear Algebra")
    rv = Concept(user_id=user.id, document_id=probability.id, name="Random Variables")
    eigen = Concept(user_id=user.id, document_id=algebra.id, name="Eigenvectors")
    db.add_all([rv, eigen])
    db.commit()
    algebra_id, eigen_id = algebra.id, eigen.id
    probability_id = probability.id
    db.close()

    response = client.delete(f"/api/v1/study-spaces/{probability_id}")
    assert response.status_code == 202

    db = client.SessionLocal()
    surviving = db.query(Concept).filter(Concept.document_id == algebra_id).all()
    removed = db.query(Concept).filter(Concept.document_id == probability_id).all()
    db.close()

    assert [c.id for c in surviving] == [eigen_id], "deleting one space damaged another"
    assert removed == []


# --- API isolation -----------------------------------------------------------------------------

def test_scoped_endpoints_never_return_another_spaces_data(client):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    probability = make_study_space(db, user.id, title="Probability")
    algebra = make_study_space(db, user.id, title="Linear Algebra")
    db.add(Concept(user_id=user.id, document_id=probability.id, name="Random Variables"))
    db.add(Concept(user_id=user.id, document_id=algebra.id, name="Eigenvectors"))
    db.commit()
    probability_id, algebra_id = probability.id, algebra.id
    db.close()

    probability_path = client.get(f"/api/v1/study-spaces/{probability_id}/learning-path").json()
    algebra_path = client.get(f"/api/v1/study-spaces/{algebra_id}/learning-path").json()

    assert [b["candidate"]["concept_name"] for b in probability_path] == ["Random Variables"]
    assert [b["candidate"]["concept_name"] for b in algebra_path] == ["Eigenvectors"]


def test_teaching_endpoints_refuse_to_run_without_a_space(client):
    """The removed global entry points. Each used to answer "teach me anything from anywhere"."""
    assert client.post("/api/v1/notifications/generate").status_code == 422
    assert client.post("/api/v1/expansions/run").status_code == 422
    assert client.get("/api/v1/expansions/pending").status_code == 422
    # The global learning routes are gone entirely, not merely scoped.
    assert client.get("/api/v1/learning/next").status_code == 404
    assert client.get("/api/v1/learning/candidates").status_code == 404


# --- Study Space home (§21) --------------------------------------------------------------------

def test_the_space_home_reports_only_its_own_progress(client):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)

    probability = make_study_space(db, user.id, title="Probability")
    algebra = make_study_space(db, user.id, title="Linear Algebra")
    probability.concept_count = 1
    algebra.concept_count = 1
    rv = Concept(user_id=user.id, document_id=probability.id, name="Random Variables")
    eigen = Concept(user_id=user.id, document_id=algebra.id, name="Eigenvectors")
    db.add_all([rv, eigen])
    db.commit()
    db.refresh(rv)

    item = ContentItem(concept_id=rv.id, content_type="recall", payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)
    record_review(db, user.id, rv.id, item.id, "knew_it", 1000)
    db.commit()
    probability_id, algebra_id = probability.id, algebra.id
    db.close()

    studied = client.get(f"/api/v1/study-spaces/{probability_id}").json()
    untouched = client.get(f"/api/v1/study-spaces/{algebra_id}").json()

    assert studied["progress"] > 0
    assert studied["next_concept"] == "Random Variables"
    # The neighbouring space must be entirely unaffected by work done here.
    assert untouched["progress"] == 0
    assert untouched["concepts_mastered"] == 0
    assert untouched["next_concept"] == "Eigenvectors"


# --- Background jobs (§18) ---------------------------------------------------------------------

def test_background_expansion_runs_per_space_not_across_the_account(monkeypatch):
    """The scheduler's expansion tick must ask once per Study Space, never once per account."""
    from app.scheduling import scheduler_worker

    calls: list[str] = []

    async def fake_expansion(_db, _user_id, study_space_id, **_kwargs):
        calls.append(study_space_id)
        return [], {"concepts_expanded": 0}

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)
    monkeypatch.setattr(scheduler_worker, "SessionLocal", TestSession)
    monkeypatch.setattr(scheduler_worker, "run_knowledge_expansion", fake_expansion)

    db = TestSession()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    mark_active(db, user)
    db.refresh(user)
    first = make_study_space(db, user.id, title="Probability")
    second = make_study_space(db, user.id, title="Linear Algebra")
    expected = {first.id, second.id}
    db.close()

    scheduler_worker._run_knowledge_expansion_tick()

    assert set(calls) == expected, "expansion did not run once per Study Space"


# --- Progress (the simple per-subject dashboard) ------------------------------------------------

def test_progress_buckets_add_up_and_stay_within_the_space(client):
    """Every concept is in exactly one bucket, and none of another subject's concepts appear."""
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    probability = make_study_space(db, user.id, title="Probability")
    algebra = make_study_space(db, user.id, title="Linear Algebra")

    learned, untouched = (
        Concept(user_id=user.id, document_id=probability.id, name="Random Variables", status="active"),
        Concept(user_id=user.id, document_id=probability.id, name="Expectation", status="active"),
    )
    db.add_all([learned, untouched, Concept(user_id=user.id, document_id=algebra.id, name="Eigenvectors", status="active")])
    db.commit()
    db.refresh(learned)
    item = ContentItem(concept_id=learned.id, content_type="recall", payload="{}")
    db.add(item)
    db.commit()
    db.refresh(item)
    record_review(db, user.id, learned.id, item.id, "knew_it", 1000)
    db.commit()
    probability_id = probability.id
    db.close()

    body = client.get(f"/api/v1/study-spaces/{probability_id}/progress").json()

    assert body["concept_count"] == 2
    assert body["mastered"] + body["learning"] + body["not_started"] == body["concept_count"]
    names = {c["name"] for key in ("up_next", "needs_review", "recently_mastered") for c in body[key]}
    assert "Eigenvectors" not in names, "another subject's concept leaked into this subject's progress"


def test_progress_lists_are_short(client):
    """A list of fifty is a list nobody reads — every list is capped."""
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    space = make_study_space(db, user.id, title="Big Book")
    db.add_all([Concept(user_id=user.id, document_id=space.id, name=f"C{i}", status="active") for i in range(30)])
    db.commit()
    space_id = space.id
    db.close()

    body = client.get(f"/api/v1/study-spaces/{space_id}/progress").json()
    assert body["not_started"] == 30
    assert len(body["up_next"]) <= 5
