from app.core.llm.base import GenerationRequest
from app.db.models import Concept, User
from app.pipeline.extraction.embedding_codec import encode_embedding


class FakeValidationLLM:
    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        return {
            "is_genuine": True,
            "connection_type": "cross_domain",
            "evidence": "Shared eigenvector/projection machinery.",
            "confidence": 0.9,
            "suggested_teaching_angle": "Show the shared machinery side by side.",
            "difficulty": "intermediate",
        }


def _seed_default_user_with_concepts(client):
    db = client.SessionLocal()
    try:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)

        c1 = Concept(user_id=user.id, document_id="doc1", name="Eigenvectors", status="active", embedding=encode_embedding([1.0, 0.0, 0.0]))
        c2 = Concept(user_id=user.id, document_id="doc2", name="PCA", status="active", embedding=encode_embedding([0.7, 0.5, 0.0]))
        db.add_all([c1, c2])
        db.commit()
        return user.id
    finally:
        db.close()


def test_discover_creates_and_returns_opportunity(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: FakeValidationLLM())
    _seed_default_user_with_concepts(client)

    response = client.get("/api/v1/connections/discover")
    assert response.status_code == 200
    body = response.json()

    assert body["metrics"]["opportunities_created"] == 1
    assert len(body["opportunities"]) == 1
    opportunity = body["opportunities"][0]
    assert opportunity["status"] == "pending"
    assert opportunity["connection_type"] == "cross_domain"
    assert "score_breakdown" in opportunity
    assert "components" in opportunity["score_breakdown"]


def test_pending_lists_only_pending_opportunities(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: FakeValidationLLM())
    _seed_default_user_with_concepts(client)
    client.get("/api/v1/connections/discover")

    response = client.get("/api/v1/connections/pending")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_by_id_and_approve_lifecycle(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: FakeValidationLLM())
    _seed_default_user_with_concepts(client)
    discover_response = client.get("/api/v1/connections/discover")
    opportunity_id = discover_response.json()["opportunities"][0]["id"]

    get_response = client.get(f"/api/v1/connections/{opportunity_id}")
    assert get_response.status_code == 200
    assert get_response.json()["status"] == "pending"

    approve_response = client.post(f"/api/v1/connections/{opportunity_id}/approve")
    assert approve_response.status_code == 200
    assert approve_response.json()["status"] == "approved"

    # approved opportunities no longer show up in /pending
    pending_response = client.get("/api/v1/connections/pending")
    assert pending_response.json() == []


def test_reject_lifecycle(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: FakeValidationLLM())
    _seed_default_user_with_concepts(client)
    discover_response = client.get("/api/v1/connections/discover")
    opportunity_id = discover_response.json()["opportunities"][0]["id"]

    reject_response = client.post(f"/api/v1/connections/{opportunity_id}/reject")
    assert reject_response.status_code == 200
    assert reject_response.json()["status"] == "rejected"


def test_get_unknown_id_returns_404(client):
    response = client.get("/api/v1/connections/does-not-exist")
    assert response.status_code == 404


def test_discover_with_no_concepts_returns_empty(client):
    response = client.get("/api/v1/connections/discover")
    assert response.status_code == 200
    assert response.json()["opportunities"] == []
