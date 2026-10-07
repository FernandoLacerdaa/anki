"""Study Spaces: library, scoped teaching, precompute-first serving, and safe deletion
(IMPROVEMENTS.md)."""

import json

from app.core.llm.base import GenerationRequest
from app.db.models import (
    Concept,
    ContentItem,
    Document,
    ExpansionOpportunity,
    NotificationQueueItem,
    ReviewState,
    User,
)


class FakeTeacherLLM:
    """Only used on the live-generation fallback; the fast path never calls it."""

    def __init__(self) -> None:
        self.calls = 0

    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        self.calls += 1
        return {
            "headline": "Live-generated headline",
            "blocks": [{"block_type": "intuition", "content": "x", "latex": None}],
            "grounding": "inferred",
        }


def _user(db):
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _space(db, user, *, title="A Space", subject="Statistics", concept_count=3, filename="lec.pdf"):
    doc = Document(
        user_id=user.id,
        filename=filename,
        storage_key=f"documents/{user.id}/{filename}",
        status="processed",
        title=title,
        subject=subject,
        concept_count=concept_count,
        dominant_topics=json.dumps(["a", "b"]),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def _concept(db, user, space, name="OLS"):
    concept = Concept(user_id=user.id, document_id=space.id, name=name, summary="s", node_type="formula", status="active")
    db.add(concept)
    db.commit()
    db.refresh(concept)
    return concept


def _pooled_opportunity(db, space, concept, strategy="intuition"):
    item = ContentItem(
        concept_id=concept.id,
        content_type="opportunity",
        strategy=strategy,
        document_id=space.id,
        payload=json.dumps({"headline": f"{strategy} for {concept.name}", "blocks": []}),
        grounding="inferred",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def test_library_lists_cards_and_hides_deleted(client):
    db = client.SessionLocal()
    try:
        user = _user(db)
        _space(db, user, title="Bayesian Statistics", concept_count=48)
        deleted = _space(db, user, title="Old Space", filename="old.pdf")
        from datetime import datetime, timezone

        deleted.deleted_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()

    response = client.get("/api/v1/study-spaces")
    assert response.status_code == 200
    cards = response.json()
    assert len(cards) == 1
    assert cards[0]["title"] == "Bayesian Statistics"
    assert cards[0]["concept_count"] == 48
    # Lightweight card — no graph, no concepts, no previews. `progress` is a single float the
    # library computes in one grouped aggregate, not a payload the watch has to unpack.
    assert set(cards[0].keys()) == {
        "id",
        "title",
        "subject",
        "concept_count",
        "status",
        "last_studied_at",
        "progress",
        # Organizational only — which shelf the space sits on. It never affects what is taught.
        "folder_id",
    }


def test_card_progress_counts_unstudied_concepts_as_zero(client):
    """Progress is "how much of this space have I learned", not "how well am I doing on the bits
    I've seen" — so a concept with no ReviewState must drag the average down, not be skipped."""
    db = client.SessionLocal()
    try:
        user = _user(db)
        space = _space(db, user, concept_count=4)
        # Two of four concepts studied, at full mastery -> 50% of the space learned.
        for i in range(2):
            concept = _concept(db, user, space, name=f"Studied {i}")
            db.add(ReviewState(user_id=user.id, concept_id=concept.id, knowledge_state="understood", mastery=1.0))
        for i in range(2):
            _concept(db, user, space, name=f"Untouched {i}")
        db.commit()
    finally:
        db.close()

    card = client.get("/api/v1/study-spaces").json()[0]
    assert card["progress"] == 0.5


def test_card_progress_is_zero_for_a_never_studied_space(client):
    db = client.SessionLocal()
    try:
        user = _user(db)
        space = _space(db, user, concept_count=3)
        _concept(db, user, space)
        db.commit()
    finally:
        db.close()

    assert client.get("/api/v1/study-spaces").json()[0]["progress"] == 0.0


def test_card_progress_is_clamped_and_survives_a_zero_concept_space(client):
    # A space whose ingestion produced no concepts must not divide by zero.
    db = client.SessionLocal()
    try:
        user = _user(db)
        _space(db, user, concept_count=0)
        db.commit()
    finally:
        db.close()

    card = client.get("/api/v1/study-spaces").json()[0]
    assert card["progress"] == 0.0


def test_library_stays_a_constant_number_of_queries_as_spaces_grow(client):
    """The library's promise is that it opens instantly. Progress must be one grouped aggregate for
    all spaces — never one query per card, which would make the home screen slower with every
    document the student adds."""
    db = client.SessionLocal()
    try:
        user = _user(db)
        for i in range(8):
            space = _space(db, user, title=f"Space {i}", filename=f"s{i}.pdf", concept_count=2)
            _concept(db, user, space, name=f"C{i}")
        db.commit()
    finally:
        db.close()

    from sqlalchemy import event
    from app.db.base import engine

    statements: list[str] = []

    def record(conn, cursor, statement, params, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.get("/api/v1/study-spaces")
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert len(response.json()) == 8
    # One aggregate covers every card; the count must not scale with the number of spaces.
    aggregates = [s for s in statements if "sum(" in s.lower() and "review_states" in s.lower()]
    assert len(aggregates) <= 1, f"progress ran {len(aggregates)} aggregate queries for 8 cards"


def test_card_falls_back_to_a_cleaned_filename_when_metadata_missing(client):
    db = client.SessionLocal()
    try:
        user = _user(db)
        doc = Document(user_id=user.id, filename="lecture7_final_version.pdf", storage_key="k", status="processed")
        db.add(doc)
        db.commit()
    finally:
        db.close()

    card = client.get("/api/v1/study-spaces").json()[0]
    assert card["title"] == "Lecture7 Final Version"  # never the raw filename


def test_detail_returns_metadata(client):
    db = client.SessionLocal()
    try:
        user = _user(db)
        space = _space(db, user, title="Convex Optimization")
        space_id = space.id
    finally:
        db.close()

    detail = client.get(f"/api/v1/study-spaces/{space_id}").json()
    assert detail["title"] == "Convex Optimization"
    assert detail["dominant_topics"] == ["a", "b"]


def test_next_serves_precomputed_without_an_llm_call(client, monkeypatch):
    fake = FakeTeacherLLM()
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: fake)
    db = client.SessionLocal()
    try:
        user = _user(db)
        space = _space(db, user)
        concept = _concept(db, user, space)
        _pooled_opportunity(db, space, concept, strategy="intuition")
        space_id = space.id
    finally:
        db.close()

    response = client.post(f"/api/v1/study-spaces/{space_id}/next")
    assert response.status_code == 200
    body = response.json()
    assert body["headline"] == "intuition for OLS"
    assert body["reason"].get("served_from") == "precomputed_pool"
    assert fake.calls == 0, "the fast path made a synchronous LLM call"


def test_next_updates_last_studied(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    db = client.SessionLocal()
    try:
        user = _user(db)
        space = _space(db, user)
        concept = _concept(db, user, space)
        _pooled_opportunity(db, space, concept)
        space_id = space.id
    finally:
        db.close()

    assert client.get(f"/api/v1/study-spaces/{space_id}").json()["last_studied_at"] is None
    client.post(f"/api/v1/study-spaces/{space_id}/next")
    assert client.get(f"/api/v1/study-spaces/{space_id}").json()["last_studied_at"] is not None


def test_next_scopes_to_the_chosen_space(client, monkeypatch):
    # A pooled opportunity exists in another space; asking THIS space for the next teaching must
    # never serve the other space's content.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    db = client.SessionLocal()
    try:
        user = _user(db)
        space_a = _space(db, user, title="Space A")
        space_b = _space(db, user, title="Space B", filename="b.pdf")
        concept_b = _concept(db, user, space_b, name="Concept in B")
        _pooled_opportunity(db, space_b, concept_b)
        # space_a has a concept but NO pooled opportunity
        _concept(db, user, space_a, name="Concept in A")
        space_a_id = space_a.id
        concept_b_id = concept_b.id
    finally:
        db.close()

    # space A: its only concept has no pooled opportunity -> live generation (fallback), never B's.
    response = client.post(f"/api/v1/study-spaces/{space_a_id}/next")
    assert response.status_code == 200
    assert response.json()["concept_id"] != concept_b_id


def test_delete_responds_immediately_and_hides_the_space(client):
    db = client.SessionLocal()
    try:
        user = _user(db)
        space = _space(db, user, title="To Delete")
        space_id = space.id
    finally:
        db.close()

    response = client.delete(f"/api/v1/study-spaces/{space_id}")
    assert response.status_code == 202
    assert response.json()["status"] == "deleting"

    # gone from the library at once
    assert client.get("/api/v1/study-spaces").json() == []
    assert client.get(f"/api/v1/study-spaces/{space_id}").status_code == 404


def test_delete_purges_concepts_and_artifacts(client):
    # The SynchronousTaskQueue runs the purge inline, so by the time delete returns the cleanup
    # has completed — assert the graph and artifacts are actually gone.
    db = client.SessionLocal()
    try:
        user = _user(db)
        space = _space(db, user, title="Full Space")
        concept = _concept(db, user, space)
        _pooled_opportunity(db, space, concept)
        db.add(ExpansionOpportunity(
            concept_id=concept.id, expansion_type="assumption", title="t", insight="i",
            teaching_angle="a", educational_value=0.8, difficulty="intermediate", status="pending",
        ))
        db.add(ReviewState(user_id=user.id, concept_id=concept.id, knowledge_state="seen"))
        client.fake_storage.objects[space.storage_key] = b"pdf"
        db.commit()
        space_id, concept_id, storage_key = space.id, concept.id, space.storage_key
    finally:
        db.close()

    client.delete(f"/api/v1/study-spaces/{space_id}")

    db = client.SessionLocal()
    try:
        assert db.get(Document, space_id) is None
        assert db.get(Concept, concept_id) is None
        assert db.query(ContentItem).filter(ContentItem.concept_id == concept_id).count() == 0
        assert db.query(ExpansionOpportunity).filter(ExpansionOpportunity.concept_id == concept_id).count() == 0
        assert db.query(ReviewState).filter(ReviewState.concept_id == concept_id).count() == 0
        assert db.query(NotificationQueueItem).count() == 0
    finally:
        db.close()
    assert storage_key not in client.fake_storage.objects


def test_delete_unknown_space_returns_404(client):
    assert client.delete("/api/v1/study-spaces/nope").status_code == 404
