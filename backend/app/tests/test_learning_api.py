from app.db.models import Concept, ContentItem, User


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
        db.refresh(concept)
        return concept.id
    finally:
        db.close()


def test_learning_next_404_with_no_concepts(client):
    response = client.get("/api/v1/learning/next")
    assert response.status_code == 404


def test_learning_next_returns_structured_decision(client):
    _seed_default_user_with_concept(client)

    response = client.get("/api/v1/learning/next")
    assert response.status_code == 200
    body = response.json()

    assert body["score"]["candidate"]["content_type"] == "recall"
    assert body["score"]["candidate"]["source"] == "new_concept"
    assert "total_score" in body["score"]
    assert isinstance(body["explanation"]["top_factors"], list)
    assert len(body["explanation"]["top_factors"]) > 0
    assert "decided_at" in body["metadata"]


def test_learning_candidates_returns_full_ranked_list(client):
    _seed_default_user_with_concept(client)

    response = client.get("/api/v1/learning/candidates")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert "components" in body[0]
    assert "contributions" in body[0]


def test_learning_explanation_for_eligible_candidate(client):
    concept_id = _seed_default_user_with_concept(client)

    response = client.get("/api/v1/learning/explanation", params={"concept_id": concept_id, "content_type": "recall"})
    assert response.status_code == 200
    body = response.json()
    assert len(body["all_factors"]) == 11  # every named scoring component is represented


def test_learning_explanation_404_for_ineligible_candidate(client):
    concept_id = _seed_default_user_with_concept(client)

    response = client.get("/api/v1/learning/explanation", params={"concept_id": concept_id, "content_type": "challenge"})
    assert response.status_code == 404
