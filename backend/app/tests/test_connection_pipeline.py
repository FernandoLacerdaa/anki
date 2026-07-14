import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.llm.base import GenerationRequest
from app.db.base import Base
from app.db.models import Concept, ConnectionOpportunity, User
from app.pipeline.connection_discovery.pipeline import discover_connections
from app.pipeline.extraction.embedding_codec import encode_embedding


class FakeValidationLLM:
    def __init__(self, is_genuine: bool = True, confidence: float = 0.9):
        self.is_genuine = is_genuine
        self.confidence = confidence
        self.calls = 0

    async def generate(self, request: GenerationRequest):
        raise NotImplementedError

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        self.calls += 1
        return {
            "is_genuine": self.is_genuine,
            "connection_type": "cross_domain",
            "evidence": "Both rely on the same underlying linear-algebra structure.",
            "confidence": self.confidence,
            "suggested_teaching_angle": "Show the shared projection/eigenvector machinery side by side.",
            "difficulty": "intermediate",
        }


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture()
def user(db):
    u = User(email="t@t.com")
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _seed_concepts(db, user_id):
    c1 = Concept(user_id=user_id, document_id="doc1", name="Eigenvectors", status="active", embedding=encode_embedding([1.0, 0.0, 0.0]))
    c2 = Concept(user_id=user_id, document_id="doc2", name="PCA", status="active", embedding=encode_embedding([0.7, 0.5, 0.0]))
    c3 = Concept(user_id=user_id, document_id="doc2", name="Cooking", status="active", embedding=encode_embedding([0.0, 0.0, 1.0]))
    db.add_all([c1, c2, c3])
    db.commit()
    return c1, c2, c3


@pytest.mark.anyio
async def test_pipeline_creates_pending_opportunity_for_genuine_connection(db, user, monkeypatch):
    fake = FakeValidationLLM(is_genuine=True, confidence=0.9)
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: fake)
    _seed_concepts(db, user.id)

    created, metrics = await discover_connections(db, user.id, top_k=5)

    assert metrics["candidate_pairs_generated"] == 2  # Eigenvectors-PCA, Eigenvectors-Cooking
    assert metrics["after_similarity_band"] == 1  # only Eigenvectors-PCA is in the moderate band
    assert len(created) == 1
    assert created[0].status == "pending"
    assert fake.calls == 1


@pytest.mark.anyio
async def test_low_confidence_or_non_genuine_connection_is_rejected_not_pending(db, user, monkeypatch):
    fake = FakeValidationLLM(is_genuine=False, confidence=0.9)
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: fake)
    _seed_concepts(db, user.id)

    created, metrics = await discover_connections(db, user.id, top_k=5)
    assert len(created) == 1
    assert created[0].status == "rejected"


@pytest.mark.anyio
async def test_second_run_does_not_recreate_or_revalidate_same_pair(db, user, monkeypatch):
    fake = FakeValidationLLM(is_genuine=True, confidence=0.9)
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: fake)
    _seed_concepts(db, user.id)

    await discover_connections(db, user.id, top_k=5)
    assert fake.calls == 1

    created_again, metrics_again = await discover_connections(db, user.id, top_k=5)
    assert created_again == []
    assert metrics_again["opportunities_created"] == 0
    assert fake.calls == 1  # no new LLM call for the already-processed pair

    total_opportunities = db.query(ConnectionOpportunity).count()
    assert total_opportunities == 1


@pytest.mark.anyio
async def test_top_k_caps_llm_validation_calls(db, user, monkeypatch):
    fake = FakeValidationLLM(is_genuine=True, confidence=0.9)
    monkeypatch.setattr("app.pipeline.connection_discovery.llm_validation.get_llm_client", lambda: fake)

    # three concepts all in the moderate similarity band with each other, cross-document
    c1 = Concept(user_id=user.id, document_id="doc1", name="A", status="active", embedding=encode_embedding([1.0, 0.0, 0.0]))
    c2 = Concept(user_id=user.id, document_id="doc2", name="B", status="active", embedding=encode_embedding([0.7, 0.5, 0.0]))
    c3 = Concept(user_id=user.id, document_id="doc3", name="C", status="active", embedding=encode_embedding([0.75, 0.45, 0.0]))
    db.add_all([c1, c2, c3])
    db.commit()

    created, metrics = await discover_connections(db, user.id, top_k=1)
    assert metrics["ranked_for_llm_validation"] == 1
    assert len(created) == 1
    assert fake.calls == 1
