import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ConnectionOpportunity, User
from app.pipeline.connection_discovery.candidate_pairs import (
    filter_by_similarity_band,
    filter_existing_relationships,
    generate_cross_document_pairs,
)
from app.pipeline.extraction.embedding_codec import encode_embedding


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


def _concept(db, user_id, name, document_id=None, embedding=None):
    c = Concept(user_id=user_id, name=name, document_id=document_id, embedding=encode_embedding(embedding) if embedding else None)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def test_same_document_pairs_are_excluded(db, user):
    a = _concept(db, user.id, "A", document_id="doc1")
    b = _concept(db, user.id, "B", document_id="doc1")
    pairs = generate_cross_document_pairs([a, b])
    assert pairs == []


def test_cross_document_pairs_are_included(db, user):
    a = _concept(db, user.id, "A", document_id="doc1")
    b = _concept(db, user.id, "B", document_id="doc2")
    pairs = generate_cross_document_pairs([a, b])
    assert len(pairs) == 1


def test_none_document_id_still_pairs_with_others(db, user):
    a = _concept(db, user.id, "A", document_id=None)
    b = _concept(db, user.id, "B", document_id="doc2")
    pairs = generate_cross_document_pairs([a, b])
    assert len(pairs) == 1


def test_existing_edge_excludes_pair(db, user):
    a = _concept(db, user.id, "A", document_id="doc1")
    b = _concept(db, user.id, "B", document_id="doc2")
    db.add(ConceptEdge(from_concept_id=a.id, to_concept_id=b.id, relation_type="sibling"))
    db.commit()

    pairs = generate_cross_document_pairs([a, b])
    filtered = filter_existing_relationships(db, pairs)
    assert filtered == []


def test_existing_opportunity_excludes_pair_regardless_of_order(db, user):
    a = _concept(db, user.id, "A", document_id="doc1")
    b = _concept(db, user.id, "B", document_id="doc2")
    # stored in reverse order deliberately — dedup must be order-agnostic
    db.add(
        ConnectionOpportunity(
            concept_a_id=b.id,
            concept_b_id=a.id,
            connection_type="concept_to_concept",
            evidence="x",
            confidence=0.9,
            educational_value=0.5,
            transfer_potential=0.5,
            estimated_learning_gain=0.5,
            suggested_teaching_angle="x",
            difficulty="beginner",
            score_breakdown="{}",
        )
    )
    db.commit()

    pairs = generate_cross_document_pairs([a, b])
    filtered = filter_existing_relationships(db, pairs)
    assert filtered == []


def test_similarity_band_excludes_too_similar_and_too_dissimilar(db, user):
    near_dup = _concept(db, user.id, "NearDup", document_id="doc1", embedding=[1.0, 0.0, 0.0])
    near_dup_match = _concept(db, user.id, "NearDupMatch", document_id="doc2", embedding=[0.99, 0.01, 0.0])
    moderate = _concept(db, user.id, "Moderate", document_id="doc2", embedding=[0.7, 0.5, 0.0])
    unrelated = _concept(db, user.id, "Unrelated", document_id="doc2", embedding=[0.0, 0.0, 1.0])

    pairs = [(near_dup, near_dup_match), (near_dup, moderate), (near_dup, unrelated)]
    similar = filter_by_similarity_band(pairs)

    names = {(p.concept_a_name, p.concept_b_name) for p in similar}
    assert ("NearDup", "Moderate") in names
    assert ("NearDup", "NearDupMatch") not in names  # too similar — dedup territory, not discovery
    assert ("NearDup", "Unrelated") not in names  # too dissimilar — not meaningfully related


def test_concepts_without_embedding_are_skipped_not_treated_as_zero_similarity(db, user):
    with_embedding = _concept(db, user.id, "A", document_id="doc1", embedding=[1.0, 0.0, 0.0])
    without_embedding = _concept(db, user.id, "B", document_id="doc2")  # embedding=None
    similar = filter_by_similarity_band([(with_embedding, without_embedding)])
    assert similar == []
