"""The subject-specific learning path (NEW_STRUCTURE.MD §6, §15).

These replace the old `/learning/*` tests. The endpoints moved under `/study-spaces/{id}/` for a
reason the tests are here to hold: "what should I learn next" is a question about a subject, not
about an account. The old routes answered it across every concept the student owned.
"""

from app.db.models import Concept, ContentItem, User
from app.tests.conftest import make_study_space


def _seed(client, title="Optimization", concept_name="Gradient Descent"):
    """Returns (concept_id, study_space_id)."""
    db = client.SessionLocal()
    try:
        user = db.query(User).filter(User.email == "default@local").first()
        if user is None:
            user = User(email="default@local", display_name="Default User")
            db.add(user)
            db.commit()
            db.refresh(user)

        space = make_study_space(db, user.id, title=title)
        concept = Concept(user_id=user.id, document_id=space.id, name=concept_name)
        db.add(concept)
        db.commit()
        db.refresh(concept)
        return concept.id, space.id
    finally:
        db.close()


def test_learning_path_404_for_unknown_space(client):
    assert client.get("/api/v1/study-spaces/nope/learning-path").status_code == 404


def test_next_decision_404_when_the_space_has_nothing_to_teach(client):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    space_id = make_study_space(db, user.id, title="Empty").id
    db.close()

    assert client.get(f"/api/v1/study-spaces/{space_id}/next-decision").status_code == 404


def test_next_decision_returns_a_structured_decision(client):
    _concept_id, space_id = _seed(client)

    response = client.get(f"/api/v1/study-spaces/{space_id}/next-decision")
    assert response.status_code == 200
    body = response.json()

    assert body["score"]["candidate"]["content_type"] == "recall"
    assert body["score"]["candidate"]["source"] == "new_concept"
    assert "total_score" in body["score"]
    assert isinstance(body["explanation"]["top_factors"], list)
    assert len(body["explanation"]["top_factors"]) > 0
    assert "decided_at" in body["metadata"]


def test_learning_path_returns_the_full_ranked_list_with_breakdowns(client):
    _concept_id, space_id = _seed(client)

    response = client.get(f"/api/v1/study-spaces/{space_id}/learning-path")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert "components" in body[0]
    assert "contributions" in body[0]
    assert len(body[0]["components"]) == 11  # every named scoring component stays visible


def test_learning_path_never_includes_another_spaces_concepts(client):
    """The isolation guarantee, at the API boundary (NEW_STRUCTURE.MD §25)."""
    probability_concept, probability_space = _seed(client, "Probability", "Random Variables")
    algebra_concept, algebra_space = _seed(client, "Linear Algebra", "Eigenvectors")

    probability_path = client.get(f"/api/v1/study-spaces/{probability_space}/learning-path").json()
    algebra_path = client.get(f"/api/v1/study-spaces/{algebra_space}/learning-path").json()

    assert [b["candidate"]["concept_id"] for b in probability_path] == [probability_concept]
    assert [b["candidate"]["concept_id"] for b in algebra_path] == [algebra_concept]


def test_next_decision_never_crosses_into_another_space(client):
    _probability_concept, probability_space = _seed(client, "Probability", "Random Variables")
    algebra_concept, _algebra_space = _seed(client, "Linear Algebra", "Eigenvectors")

    decision = client.get(f"/api/v1/study-spaces/{probability_space}/next-decision").json()
    assert decision["score"]["candidate"]["concept_id"] != algebra_concept
    assert decision["score"]["candidate"]["concept_name"] == "Random Variables"
