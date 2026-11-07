import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.llm.base import GenerationRequest
from app.db.base import Base
from app.db.models import Concept, NotificationQueueItem, User
from app.tests.conftest import make_study_space, mark_active
from app.scheduling.scheduler_worker import MAX_QUEUED_NOTIFICATIONS, _run_notification_tick


class FakeAdaptiveLLM:
    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        return {
            "headline": "Test headline",
            "blocks": [
                {"block_type": "intuition", "content": "x"},
                {"block_type": "reflection", "content": "y"},
            ],
            "grounding": "inferred",
        }


@pytest.fixture()
def engine_and_session(monkeypatch):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)
    # scheduler_worker.py imports SessionLocal directly (it owns its own session, same as
    # ingest.py) — redirect it to the isolated test engine, same pattern as conftest.py's client
    # fixture uses for the ingestion pipeline.
    monkeypatch.setattr("app.scheduling.scheduler_worker.SessionLocal", TestSession)
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: FakeAdaptiveLLM())
    return engine, TestSession


def test_tick_generates_a_notification_when_a_concept_exists(engine_and_session):
    _engine, TestSession = engine_and_session
    db = TestSession()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    mark_active(db, user)
    space = make_study_space(db, user.id, title="Optimization")
    db.add(Concept(user_id=user.id, document_id=space.id, name="Gradient Descent", status="active"))
    db.commit()
    db.close()

    _run_notification_tick()

    db = TestSession()
    count = db.query(NotificationQueueItem).filter(NotificationQueueItem.status == "queued").count()
    db.close()
    assert count == 1


def test_tick_is_a_no_op_with_no_concepts(engine_and_session):
    _engine, TestSession = engine_and_session
    # no concepts seeded at all — the orchestrator has nothing to select
    _run_notification_tick()  # must not raise

    db = TestSession()
    count = db.query(NotificationQueueItem).count()
    db.close()
    assert count == 0


def test_tick_skips_once_queue_is_full(engine_and_session):
    _engine, TestSession = engine_and_session
    db = TestSession()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    mark_active(db, user)
    space = make_study_space(db, user.id, title="Optimization")
    db.add(Concept(user_id=user.id, document_id=space.id, name="Gradient Descent", status="active"))
    db.commit()
    db.close()

    for _ in range(MAX_QUEUED_NOTIFICATIONS + 2):
        _run_notification_tick()

    db = TestSession()
    count = db.query(NotificationQueueItem).filter(NotificationQueueItem.status == "queued").count()
    db.close()
    assert count == MAX_QUEUED_NOTIFICATIONS
