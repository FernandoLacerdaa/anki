"""The /expansions API (FEATURES.md Knowledge Expansion Engine)."""

from app.core.llm.base import GenerationRequest
from app.tests.conftest import make_study_space
from app.db.models import Concept, User


class FakeExpansionLLM:
    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        return {
            "expansions": [
                {
                    "expansion_type": "hidden_intuition",
                    "title": "It is a projection",
                    "insight": "The estimator projects the target onto the span of the features.",
                    "teaching_angle": "Draw the projection.",
                    "educational_value": 0.9,
                    "difficulty": "intermediate",
                    "already_in_notes": False,
                },
                {
                    "expansion_type": "failure_mode",
                    "title": "Collinear features break it",
                    "insight": "Duplicate features make the normal matrix singular.",
                    "teaching_angle": "Ask about duplicated columns.",
                    "educational_value": 0.75,
                    "difficulty": "advanced",
                    "already_in_notes": False,
                },
            ]
        }


def _seed_concept(client, name="OLS Estimator"):
    """Returns (concept_id, study_space_id) — expansion is per-space, so the concept needs one."""
    db = client.SessionLocal()
    try:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)
        space = make_study_space(db, user.id, title="Regression")
        concept = Concept(
            user_id=user.id,
            document_id=space.id,
            name=name,
            summary="s",
            node_type="formula",
            latex=r"\hat\theta",
        )
        db.add(concept)
        db.commit()
        db.refresh(concept)
        return concept.id, space.id
    finally:
        db.close()


def _patch(monkeypatch, fake):
    monkeypatch.setattr("app.pipeline.knowledge_expansion.engine.get_llm_client", lambda: fake)


def test_run_generates_and_lists_expansions(client, monkeypatch):
    _patch(monkeypatch, FakeExpansionLLM())
    _concept_id, space_id = _seed_concept(client)

    run = client.post(f"/api/v1/expansions/run?study_space_id={space_id}")
    assert run.status_code == 201
    body = run.json()
    assert len(body["opportunities"]) == 2
    assert body["metrics"]["expansions_created"] == 2

    pending = client.get(f"/api/v1/expansions/pending?study_space_id={space_id}")
    assert pending.status_code == 200
    assert len(pending.json()) == 2
    # ordered by educational value, highest first
    assert pending.json()[0]["educational_value"] >= pending.json()[1]["educational_value"]


def test_expand_one_concept_on_demand(client, monkeypatch):
    _patch(monkeypatch, FakeExpansionLLM())
    concept_id, space_id = _seed_concept(client)

    response = client.post(f"/api/v1/expansions/concepts/{concept_id}")
    assert response.status_code == 201
    assert len(response.json()) == 2

    listed = client.get(f"/api/v1/expansions/concepts/{concept_id}")
    assert {e["expansion_type"] for e in listed.json()} == {"hidden_intuition", "failure_mode"}


def test_expand_unknown_concept_returns_404(client):
    assert client.post("/api/v1/expansions/concepts/does-not-exist").status_code == 404


def test_reject_expansion_removes_it_from_pending(client, monkeypatch):
    _patch(monkeypatch, FakeExpansionLLM())
    _concept_id, space_id = _seed_concept(client)
    client.post(f"/api/v1/expansions/run?study_space_id={space_id}")

    first = client.get(f"/api/v1/expansions/pending?study_space_id={space_id}").json()[0]
    rejected = client.post(f"/api/v1/expansions/{first['id']}/reject")
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    remaining = [e["id"] for e in client.get(f"/api/v1/expansions/pending?study_space_id={space_id}").json()]
    assert first["id"] not in remaining


def test_get_unknown_expansion_returns_404(client):
    assert client.get("/api/v1/expansions/nope").status_code == 404
