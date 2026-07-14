from app.core.llm.base import GenerationRequest
from app.db.models import Concept, User


class FakeAdaptiveLLM:
    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        return {
            "headline": "Test headline",
            "blocks": [
                {"block_type": "intuition", "content": "Intuition block."},
                {"block_type": "reflection", "content": "Reflection block."},
            ],
            "grounding": "inferred",
        }


def _seed_default_user_with_concept(client):
    db = client.SessionLocal()
    try:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)
        concept = Concept(user_id=user.id, name="Gradient Descent")
        db.add(concept)
        db.commit()
        return concept.id
    finally:
        db.close()


def test_generate_404_with_no_concepts(client):
    response = client.post("/api/v1/notifications/generate")
    assert response.status_code == 404


def test_generate_returns_structured_notification(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _seed_default_user_with_concept(client)

    response = client.post("/api/v1/notifications/generate")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued"
    assert body["headline"] == "Test headline"
    assert len(body["blocks"]) == 2
    assert "why_now" in body["reason"]


def test_queued_and_get_by_id(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _seed_default_user_with_concept(client)
    client.post("/api/v1/notifications/generate")

    queued_response = client.get("/api/v1/notifications/queued")
    assert queued_response.status_code == 200
    assert len(queued_response.json()) == 1

    notification_id = queued_response.json()[0]["id"]
    get_response = client.get(f"/api/v1/notifications/{notification_id}")
    assert get_response.status_code == 200


def test_interact_updates_status_and_queue(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _seed_default_user_with_concept(client)
    notification_id = client.post("/api/v1/notifications/generate").json()["id"]

    response = client.post(f"/api/v1/notifications/{notification_id}/interact", json={"interaction_type": "dismiss"})
    assert response.status_code == 200
    assert response.json()["status"] == "dismissed"

    # dismissed notifications no longer show up in /queued
    assert client.get("/api/v1/notifications/queued").json() == []


def test_interact_invalid_type_returns_400(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _seed_default_user_with_concept(client)
    notification_id = client.post("/api/v1/notifications/generate").json()["id"]

    response = client.post(f"/api/v1/notifications/{notification_id}/interact", json={"interaction_type": "bogus"})
    assert response.status_code == 400


def test_interact_unknown_notification_returns_404(client):
    response = client.post("/api/v1/notifications/does-not-exist/interact", json={"interaction_type": "dismiss"})
    assert response.status_code == 404
