from app.db.models import Concept, ContentItem, User


def _seed_concept_and_content_item(client, content_type="recall"):
    db = client.SessionLocal()
    try:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)

        concept = Concept(user_id=user.id, name="Gradient Descent")
        db.add(concept)
        db.commit()
        db.refresh(concept)

        item = ContentItem(concept_id=concept.id, content_type=content_type, payload="{}")
        db.add(item)
        db.commit()
        db.refresh(item)
        return concept.id, item.id
    finally:
        db.close()


def test_submit_review_and_fetch_state_round_trip(client):
    concept_id, content_item_id = _seed_concept_and_content_item(client)

    response = client.post(
        "/api/v1/reviews",
        json={
            "concept_id": concept_id,
            "content_item_id": content_item_id,
            "response_type": "knew_it",
            "response_time_ms": 1200,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["concept_id"] == concept_id
    assert body["knowledge_state"] == "recognized"
    assert body["reps"] == 1

    state_response = client.get(f"/api/v1/reviews/state/{concept_id}")
    assert state_response.status_code == 200
    assert state_response.json()["knowledge_state"] == "recognized"


def test_review_state_404_before_any_review(client):
    concept_id, _ = _seed_concept_and_content_item(client)
    response = client.get(f"/api/v1/reviews/state/{concept_id}")
    assert response.status_code == 404


def test_submit_review_unknown_content_item_returns_404(client):
    concept_id, _ = _seed_concept_and_content_item(client)
    response = client.post(
        "/api/v1/reviews",
        json={
            "concept_id": concept_id,
            "content_item_id": "does-not-exist",
            "response_type": "knew_it",
        },
    )
    assert response.status_code == 404
