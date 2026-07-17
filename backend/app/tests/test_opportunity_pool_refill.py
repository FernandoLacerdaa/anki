"""Reactive opportunity-pool refill.

The regression these lock down is one that live measurement caught, not a unit test: the pool was
only ever filled at ingestion, so normal use drained it and *every* lesson afterwards fell back to
a ~3s live LLM call — permanently. Serving now tops the pool up in the background.
"""

import json

import pytest

import app.pipeline.generation.opportunities as opportunities_module
from app.core.llm.base import GenerationRequest
from app.db.models import Concept, ContentItem, Document, User
from app.pipeline.generation.opportunities import count_unserved_opportunities


@pytest.fixture(autouse=True)
def _clear_refill_guard():
    """The in-flight set is module-level state. Tests that schedule a refill without running it
    (RecordingQueue) would otherwise leave the space claimed and silently suppress refills in a
    later test — the kind of cross-test leak that makes a suite lie."""
    opportunities_module._refills_in_flight.clear()
    yield
    opportunities_module._refills_in_flight.clear()


class FakeTeacherLLM:
    def __init__(self) -> None:
        self.calls = 0

    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        self.calls += 1
        return {
            "headline": "Generated headline",
            "blocks": [{"block_type": "intuition", "content": "x", "latex": None}],
            "grounding": "inferred",
        }


class RecordingQueue:
    """Captures enqueues instead of running them, so a test can assert *that* a refill was
    scheduled without paying for the generation."""

    def __init__(self) -> None:
        self.jobs: list[tuple] = []

    def enqueue(self, func, *args, **kwargs) -> None:
        self.jobs.append((func, args, kwargs))


def _seed(client, *, pooled: int):
    db = client.SessionLocal()
    try:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)

        doc = Document(user_id=user.id, filename="l.pdf", storage_key="k", status="processed")
        db.add(doc)
        db.commit()
        db.refresh(doc)

        concept = Concept(user_id=user.id, document_id=doc.id, name="OLS", summary="s", node_type="formula")
        db.add(concept)
        db.commit()
        db.refresh(concept)

        for i in range(pooled):
            db.add(
                ContentItem(
                    concept_id=concept.id,
                    content_type="opportunity",
                    strategy=f"strategy_{i}",
                    document_id=doc.id,
                    payload=json.dumps({"headline": f"pooled {i}", "blocks": []}),
                    grounding="inferred",
                )
            )
        db.commit()
        return user.id, doc.id
    finally:
        db.close()


def _install_queue(monkeypatch, client, queue):
    from app.dependencies import get_task_queue
    from app.main import app

    app.dependency_overrides[get_task_queue] = lambda: queue


def test_counts_only_unserved_opportunities(client):
    user_id, space_id = _seed(client, pooled=3)
    db = client.SessionLocal()
    try:
        assert count_unserved_opportunities(db, user_id, space_id) == 3
    finally:
        db.close()

    # Serving one must decrement the count — that's what drives the refill decision.
    client.post(f"/api/v1/study-spaces/{space_id}/next")
    db = client.SessionLocal()
    try:
        assert count_unserved_opportunities(db, user_id, space_id) == 2
    finally:
        db.close()


def test_a_healthy_pool_schedules_no_refill(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    queue = RecordingQueue()
    _install_queue(monkeypatch, client, queue)
    _, space_id = _seed(client, pooled=5)  # target is 5, threshold 3

    client.post(f"/api/v1/study-spaces/{space_id}/next")  # 5 -> 4, still >= 3

    assert queue.jobs == [], "refilled a pool that was still healthy — wasted tokens"


def test_draining_the_pool_schedules_a_background_refill(client, monkeypatch):
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    queue = RecordingQueue()
    _install_queue(monkeypatch, client, queue)
    _, space_id = _seed(client, pooled=3)

    client.post(f"/api/v1/study-spaces/{space_id}/next")  # 3 -> 2, below the threshold of 3

    assert len(queue.jobs) == 1
    func, args, _ = queue.jobs[0]
    assert func is opportunities_module.refill_study_space_pool
    assert args[0] == space_id


def test_refill_is_scheduled_only_once_while_in_flight(client, monkeypatch):
    # Tapping "next" repeatedly must not enqueue a refill per tap — that would pay N times for one
    # top-up. The in-flight guard collapses them.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    queue = RecordingQueue()
    _install_queue(monkeypatch, client, queue)
    _, space_id = _seed(client, pooled=3)

    for _ in range(3):
        client.post(f"/api/v1/study-spaces/{space_id}/next")

    assert len(queue.jobs) == 1, f"enqueued {len(queue.jobs)} refills for one space"


def test_serving_from_an_empty_pool_still_teaches_and_schedules_a_refill(client, monkeypatch):
    # The exhausted-pool case that caused the 3s waits: it must still teach (live), AND refill so
    # the next request is fast again rather than slow forever.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeTeacherLLM())
    queue = RecordingQueue()
    _install_queue(monkeypatch, client, queue)
    _, space_id = _seed(client, pooled=0)

    response = client.post(f"/api/v1/study-spaces/{space_id}/next")

    assert response.status_code == 200  # still taught, via the live fallback
    assert len(queue.jobs) == 1, "an exhausted pool must trigger a refill or it stays exhausted"


def test_refill_job_tops_the_pool_back_up_to_target(client, monkeypatch):
    fake = FakeTeacherLLM()
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: fake)
    monkeypatch.setattr("app.pipeline.generation.opportunities.SessionLocal", client.SessionLocal)
    user_id, space_id = _seed(client, pooled=1)

    opportunities_module.refill_study_space_pool(space_id, user_id)

    db = client.SessionLocal()
    try:
        # 1 existing + generated back up to the target of 5.
        assert count_unserved_opportunities(db, user_id, space_id) == 5
    finally:
        db.close()


def test_refill_job_is_idempotent_on_a_full_pool(client, monkeypatch):
    # Safe to enqueue speculatively: a racing refill that arrives after the pool is already full
    # must spend nothing.
    fake = FakeTeacherLLM()
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: fake)
    monkeypatch.setattr("app.pipeline.generation.opportunities.SessionLocal", client.SessionLocal)
    user_id, space_id = _seed(client, pooled=5)

    opportunities_module.refill_study_space_pool(space_id, user_id)

    assert fake.calls == 0, "spent LLM calls topping up an already-full pool"


def test_refill_job_never_raises_when_generation_fails(client, monkeypatch):
    # The student's lesson is already served by the time this runs; a failure must be logged, not
    # propagated, and must not leave the space permanently marked as refilling.
    class Boom:
        async def generate(self, request):
            raise NotImplementedError

        async def generate_structured(self, request, schema):
            raise RuntimeError("provider down")

    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: Boom())
    monkeypatch.setattr("app.pipeline.generation.opportunities.SessionLocal", client.SessionLocal)
    user_id, space_id = _seed(client, pooled=0)

    opportunities_module.refill_study_space_pool(space_id, user_id)  # must not raise

    assert space_id not in opportunities_module._refills_in_flight, "a failed refill blocked all future ones"
