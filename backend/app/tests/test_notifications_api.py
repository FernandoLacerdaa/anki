from app.core.llm.base import GenerationRequest
from app.tests.conftest import make_study_space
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
    """Returns (concept_id, study_space_id).

    The concept belongs to a Study Space because teaching is space-scoped now: an unscoped concept
    is not a candidate anywhere, and `/notifications/generate` requires the space to teach from."""
    db = client.SessionLocal()
    try:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)
        space = make_study_space(db, user.id, title="Optimization")
        concept = Concept(user_id=user.id, document_id=space.id, name="Gradient Descent")
        db.add(concept)
        db.commit()
        return concept.id, space.id
    finally:
        db.close()


def test_generate_404_with_no_concepts(client):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    space = make_study_space(db, user.id, title="Empty Space")
    space_id = space.id
    db.close()

    response = client.post(f"/api/v1/notifications/generate?study_space_id={space_id}")
    assert response.status_code == 404


def test_generate_requires_a_study_space(client):
    """Teaching is never cross-subject, so the space is not optional (NEW_STRUCTURE.MD §15)."""
    assert client.post("/api/v1/notifications/generate").status_code == 422


def test_generate_returns_structured_notification(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _concept_id, space_id = _seed_default_user_with_concept(client)

    response = client.post(f"/api/v1/notifications/generate?study_space_id={space_id}")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued"
    assert body["headline"] == "Test headline"
    assert len(body["blocks"]) == 2
    assert "why_now" in body["reason"]


def test_queued_and_get_by_id(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _concept_id, space_id = _seed_default_user_with_concept(client)
    client.post(f"/api/v1/notifications/generate?study_space_id={space_id}")

    queued_response = client.get("/api/v1/notifications/queued")
    assert queued_response.status_code == 200
    assert len(queued_response.json()) == 1

    notification_id = queued_response.json()[0]["id"]
    get_response = client.get(f"/api/v1/notifications/{notification_id}")
    assert get_response.status_code == 200


def test_interact_updates_status_and_queue(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _concept_id, space_id = _seed_default_user_with_concept(client)
    notification_id = client.post(f"/api/v1/notifications/generate?study_space_id={space_id}").json()["id"]

    response = client.post(
        f"/api/v1/notifications/{notification_id}/interact", json={"interaction_type": "teach_me_more"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "responded"

    # the answered notification leaves /queued; the follow-up it generated takes its place
    queued = [n["id"] for n in client.get("/api/v1/notifications/queued").json()]
    assert notification_id not in queued
    assert response.json()["follow_up_notification_id"] in queued


def test_removed_interactions_are_rejected_by_the_api(client, monkeypatch):
    # Dismiss and Not relevant were removed from the product — a stale client sending one gets a
    # 400, not a silent no-op.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _concept_id, space_id = _seed_default_user_with_concept(client)
    notification_id = client.post(f"/api/v1/notifications/generate?study_space_id={space_id}").json()["id"]

    for removed in ("dismiss", "not_relevant", "too_easy", "too_difficult", "save_for_later"):
        response = client.post(
            f"/api/v1/notifications/{notification_id}/interact", json={"interaction_type": removed}
        )
        assert response.status_code == 400, f"{removed} should be rejected"


def test_interact_invalid_type_returns_400(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    _concept_id, space_id = _seed_default_user_with_concept(client)
    notification_id = client.post(f"/api/v1/notifications/generate?study_space_id={space_id}").json()["id"]

    response = client.post(f"/api/v1/notifications/{notification_id}/interact", json={"interaction_type": "bogus"})
    assert response.status_code == 400


def test_interact_unknown_notification_returns_404(client):
    response = client.post("/api/v1/notifications/does-not-exist/interact", json={"interaction_type": "teach_me_more"})
    assert response.status_code == 404
