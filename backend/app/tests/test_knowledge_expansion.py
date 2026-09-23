"""The Knowledge Expansion Engine (FEATURES.md).

These tests pin the philosophy, not just the mechanics: expansion is about ONE concept plus the
LLM's expertise, deliberately NOT about overlap between documents. So the key assertions are that
the engine never consults other documents, drops anything already in the notes, deduplicates by
(concept, type), and spreads coverage across a document's concepts rather than piling onto one.
"""

import asyncio

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.llm.base import GenerationRequest
from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ExpansionOpportunity, User
from app.pipeline.knowledge_expansion.engine import expand_concept, run_knowledge_expansion

USER_ID = "22222222-2222-2222-2222-222222222222"


class FakeExpansionLLM:
    """Returns a fixed set of expansion candidates. The engine — not the LLM — is responsible for
    dedup, the already-in-notes filter, the value floor, and coverage, so the fake stays dumb and
    the tests exercise the engine's logic."""

    def __init__(self, candidates=None):
        self.calls = 0
        self._candidates = candidates

    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        self.calls += 1
        if self._candidates is not None:
            return {"expansions": self._candidates}
        return {
            "expansions": [
                {
                    "expansion_type": "hidden_intuition",
                    "title": "The estimator is a projection",
                    "insight": "It projects y onto the column space of X — the residual is orthogonal to every column.",
                    "teaching_angle": "Draw the projection.",
                    "educational_value": 0.9,
                    "difficulty": "intermediate",
                    "already_in_notes": False,
                },
                {
                    "expansion_type": "assumption",
                    "title": "Full column rank is required",
                    "insight": "If X's columns are linearly dependent, X^TX is singular and the inverse doesn't exist.",
                    "teaching_angle": "Ask what happens with duplicate features.",
                    "educational_value": 0.8,
                    "difficulty": "intermediate",
                    "already_in_notes": False,
                },
            ]
        }


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path/'exp.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add(User(id=USER_ID, email="e@example.com"))
    session.commit()
    yield session
    session.close()


def _space(db, title="Test Space"):
    """Expansion is per-Study-Space now, so concepts need one to be selectable."""
    from app.tests.conftest import make_study_space

    return make_study_space(db, USER_ID, title=title)


def _concept(db, name="OLS Estimator", node_type="formula", latex=r"\hat\theta=(X^TX)^{-1}X^Ty", space_id=None):
    concept = Concept(
        user_id=USER_ID,
        document_id=space_id,
        name=name,
        summary="Least squares.",
        node_type=node_type,
        latex=latex,
        status="active",
    )
    db.add(concept)
    db.commit()
    return concept


def _patch(monkeypatch, fake):
    monkeypatch.setattr("app.pipeline.knowledge_expansion.engine.get_llm_client", lambda: fake)


def test_expands_a_single_concept_with_surrounding_knowledge(db, monkeypatch):
    _patch(monkeypatch, FakeExpansionLLM())
    concept = _concept(db)

    created = asyncio.run(expand_concept(db, concept))
    db.commit()

    assert len(created) == 2
    types = {e.expansion_type for e in created}
    assert types == {"hidden_intuition", "assumption"}
    assert all(e.concept_id == concept.id for e in created)
    assert all(e.status == "pending" for e in created)


def test_drops_expansions_the_llm_flags_as_already_in_the_notes(db, monkeypatch):
    # The entire point is to teach what is NOT written. An expansion that merely restates the
    # notes is worthless and must be discarded.
    _patch(
        monkeypatch,
        FakeExpansionLLM(
            candidates=[
                {
                    "expansion_type": "hidden_intuition",
                    "title": "Restates the definition",
                    "insight": "This is literally what the notes already say.",
                    "teaching_angle": "n/a",
                    "educational_value": 0.9,
                    "difficulty": "beginner",
                    "already_in_notes": True,
                }
            ]
        ),
    )
    concept = _concept(db)

    created = asyncio.run(expand_concept(db, concept))
    assert created == []


def test_drops_low_value_expansions(db, monkeypatch):
    _patch(
        monkeypatch,
        FakeExpansionLLM(
            candidates=[
                {
                    "expansion_type": "historical_context",
                    "title": "Weak filler",
                    "insight": "Some vaguely related history.",
                    "teaching_angle": "n/a",
                    "educational_value": 0.2,
                    "difficulty": "beginner",
                    "already_in_notes": False,
                }
            ]
        ),
    )
    concept = _concept(db)

    created = asyncio.run(expand_concept(db, concept))
    assert created == []


def test_deduplicates_by_concept_and_type_across_runs(db, monkeypatch):
    # Re-running the engine on a concept should enrich it with NEW angles, never duplicate an
    # angle it already has — the unique constraint is (concept, expansion_type).
    _patch(monkeypatch, FakeExpansionLLM())
    concept = _concept(db)

    first = asyncio.run(expand_concept(db, concept))
    db.commit()
    assert len(first) == 2

    second = asyncio.run(expand_concept(db, concept))
    db.commit()
    assert second == [], "re-running produced duplicate expansions of the same (concept, type)"

    total = db.query(ExpansionOpportunity).filter(ExpansionOpportunity.concept_id == concept.id).count()
    assert total == 2


def test_run_spreads_coverage_across_concepts_not_onto_one(db, monkeypatch):
    # A document's central concepts should each get expanded, rather than every angle piling onto
    # the single most central one.
    _patch(monkeypatch, FakeExpansionLLM())
    space = _space(db)
    a = _concept(db, name="Concept A", space_id=space.id)
    b = _concept(db, name="Concept B", space_id=space.id)
    c = _concept(db, name="Concept C", space_id=space.id)
    # Give them edges so degree ranking has something to work with.
    db.add(ConceptEdge(from_concept_id=a.id, to_concept_id=b.id, relation_type="prerequisite"))
    db.add(ConceptEdge(from_concept_id=b.id, to_concept_id=c.id, relation_type="prerequisite"))
    db.commit()

    created, metrics = asyncio.run(run_knowledge_expansion(db, USER_ID, space.id, concepts_per_run=3))

    concepts_touched = {e.concept_id for e in created}
    assert len(concepts_touched) == 3, "expansion piled onto fewer concepts than it should have"
    assert metrics["concepts_expanded"] == 3


def test_run_prefers_concepts_with_the_fewest_existing_expansions(db, monkeypatch):
    _patch(monkeypatch, FakeExpansionLLM())
    space = _space(db)
    fresh = _concept(db, name="Fresh Concept", space_id=space.id)
    saturated = _concept(db, name="Saturated Concept", space_id=space.id)
    # Pre-fill the saturated concept with an existing expansion so the engine should prefer the
    # fresh one when it can only pick a subset.
    db.add(
        ExpansionOpportunity(
            concept_id=saturated.id,
            expansion_type="hidden_intuition",
            title="pre-existing",
            insight="x",
            teaching_angle="y",
            educational_value=0.9,
            difficulty="beginner",
            status="pending",
        )
    )
    db.commit()

    created, _ = asyncio.run(run_knowledge_expansion(db, USER_ID, space.id, concepts_per_run=1))
    assert {e.concept_id for e in created} == {fresh.id}


def test_no_concepts_is_handled_not_crashed(db, monkeypatch):
    _patch(monkeypatch, FakeExpansionLLM())
    space = _space(db)
    created, metrics = asyncio.run(run_knowledge_expansion(db, USER_ID, space.id))
    assert created == []
    assert metrics["concepts_available"] == 0
