"""Skip: "not this — teach me the same material a different way" (OPUS Task 4).

Skip's whole promise is that the NEXT explanation is substantially different. These tests drive
the real endpoint and assert on that promise directly: that the strategy changes, that the
pre-generated pool is used before spending an LLM call, and that exhaustion is reported honestly
rather than papered over with a near-duplicate.
"""

import json

from app.core.llm.base import GenerationRequest
from app.db.models import Concept, ContentItem, Document, NotificationQueueItem, User


class FakeTeacherLLM:
    """Returns a valid teaching response for any strategy — the strategy CHOICE is the selector's
    job (tested in test_strategy_selector.py), so the fake never needs to be clever about it."""

    def __init__(self) -> None:
        self.calls = 0

    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        self.calls += 1
        return {
            "headline": "Test headline",
            "blocks": [
                {"block_type": "intuition", "content": "Intuition block.", "latex": None},
                {"block_type": "formula", "content": "The estimator.", "latex": r"\hat\theta = (X^TX)^{-1}X^Ty"},
            ],
            "grounding": "inferred",
        }


def _seed(client, *, node_type="formula", latex=r"\hat\theta = (X^TX)^{-1}X^Ty"):
    db = client.SessionLocal()
    try:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)

        document = Document(user_id=user.id, filename="lecture.pdf", storage_key="k", status="processed")
        db.add(document)
        db.commit()
        db.refresh(document)

        concept = Concept(
            user_id=user.id,
            document_id=document.id,
            name="Least Squares",
            summary="Minimizes squared residuals.",
            node_type=node_type,
            latex=latex,
        )
        db.add(concept)
        db.commit()
        db.refresh(concept)
        return user.id, document.id, concept.id
    finally:
        db.close()


def _add_opportunity(client, document_id, concept_id, strategy):
    db = client.SessionLocal()
    try:
        item = ContentItem(
            concept_id=concept_id,
            content_type="opportunity",
            strategy=strategy,
            document_id=document_id,
            payload=json.dumps({"headline": f"{strategy} headline", "blocks": []}),
            grounding="inferred",
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item.id
    finally:
        db.close()


def test_skip_returns_a_different_strategy(client, monkeypatch):
    fake = FakeTeacherLLM()
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: fake)
    _user_id, document_id, _concept_id = _seed(client)

    first = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()
    assert first["strategy"] is not None

    response = client.post(f"/api/v1/notifications/{first['id']}/skip")
    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "skipped"
    assert body["exhausted"] is False
    assert body["next_notification_id"] is not None
    assert body["previous_strategy"] == first["strategy"]
    assert body["next_strategy"] != first["strategy"], "skip served the same way of thinking again"


def test_skip_serves_the_pregenerated_pool_without_an_llm_call(client, monkeypatch):
    # The pool exists precisely so the common Skip costs nothing and feels instant.
    fake = FakeTeacherLLM()
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: fake)
    _, document_id, concept_id = _seed(client)

    first = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()
    calls_after_generate = fake.calls

    _add_opportunity(client, document_id, concept_id, strategy="historical_motivation")

    body = client.post(f"/api/v1/notifications/{first['id']}/skip").json()

    assert body["next_strategy"] == "historical_motivation"
    assert fake.calls == calls_after_generate, "skip spent an LLM call despite a pooled opportunity"


def test_skipped_notification_leaves_the_queue_and_the_follow_up_enters_it(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    _user_id, document_id, _concept_id = _seed(client)

    first = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()
    body = client.post(f"/api/v1/notifications/{first['id']}/skip").json()

    queued = client.get("/api/v1/notifications/queued").json()
    queued_ids = [item["id"] for item in queued]

    assert first["id"] not in queued_ids
    assert body["next_notification_id"] in queued_ids


def test_repeated_skips_never_repeat_a_strategy(client, monkeypatch):
    # OPUS.md's core sequence: each Skip must expose a different way of thinking.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    _user_id, document_id, _concept_id = _seed(client)

    notification = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()
    seen = [notification["strategy"]]

    for _ in range(4):
        body = client.post(f"/api/v1/notifications/{notification['id']}/skip").json()
        if body["exhausted"]:
            break
        assert body["next_strategy"] not in seen, f"strategy {body['next_strategy']} repeated; seen={seen}"
        seen.append(body["next_strategy"])
        notification = client.get(f"/api/v1/notifications/{body['next_notification_id']}").json()

    assert len(seen) >= 4, f"ran out of distinct angles too early: {seen}"
    assert len(set(seen)) == len(seen)


def test_skip_reports_exhaustion_honestly_rather_than_repeating_itself(client, monkeypatch):
    # A bare prose concept supports only a handful of coherent angles. Once they are spent, the
    # honest answer is "nothing further", not a reworded duplicate.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    _user_id, document_id, _concept_id = _seed(client, node_type="concept", latex=None)

    notification = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()

    exhausted = False
    for _ in range(25):
        body = client.post(f"/api/v1/notifications/{notification['id']}/skip").json()
        if body["exhausted"]:
            exhausted = True
            assert body["next_notification_id"] is None
            break
        notification = client.get(f"/api/v1/notifications/{body['next_notification_id']}").json()

    assert exhausted, "skip never reported exhaustion — it must be repeating strategies"


def test_skip_on_unknown_notification_returns_404(client):
    assert client.post("/api/v1/notifications/does-not-exist/skip").status_code == 404


def test_skip_records_an_engagement_signal_not_a_grade(client, monkeypatch):
    # Skipping says nothing about whether the student knows the concept — only that this angle
    # wasn't what they wanted. It must not be graded as a failure to recall.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    _user_id, document_id, _concept_id = _seed(client)

    first = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()
    client.post(f"/api/v1/notifications/{first['id']}/skip")

    state = client.get(f"/api/v1/reviews/state/{first['concept_id']}")
    if state.status_code == 200:
        # A skip must not have driven the concept into a "didn't know" state.
        assert state.json()["knowledge_state"] in {"unknown", "seen"}


def test_blocks_carry_rendered_math_through_to_the_client(client, monkeypatch):
    # The notation must reach the watch already rendered to Unicode (CORRECT.md Task 2), not as
    # raw LaTeX the watch would show as unreadable control sequences.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    _user_id, document_id, _concept_id = _seed(client)

    body = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()
    formula_blocks = [block for block in body["blocks"] if block["block_type"] == "formula"]

    assert formula_blocks
    latex = formula_blocks[0]["latex"]
    assert "\\" not in latex, "raw LaTeX leaked to the client instead of rendered Unicode"
    assert "θ" in latex and "ᵀ" in latex and "⁻¹" in latex  # θ̂ = (XᵀX)⁻¹Xᵀy


def test_notification_queue_status_vocabulary_includes_skipped(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    _user_id, document_id, _concept_id = _seed(client)

    first = client.post(f"/api/v1/notifications/generate?study_space_id={document_id}").json()
    client.post(f"/api/v1/notifications/{first['id']}/skip")

    db = client.SessionLocal()
    try:
        notification = db.get(NotificationQueueItem, first["id"])
        assert notification.status == "skipped"
    finally:
        db.close()
