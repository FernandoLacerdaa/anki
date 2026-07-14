import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, User
from app.pipeline.connection_discovery.structural_patterns import (
    _build_adjacency,
    graph_distance,
    shared_prerequisites,
)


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


def _concept(db, user_id, name):
    c = Concept(user_id=user_id, name=name)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def test_shared_prerequisites_found_correctly(db, user):
    linalg = _concept(db, user.id, "Linear Algebra")
    eigen = _concept(db, user.id, "Eigenvectors")
    pca = _concept(db, user.id, "PCA")
    edges = [
        ConceptEdge(from_concept_id=linalg.id, to_concept_id=eigen.id, relation_type="prerequisite"),
        ConceptEdge(from_concept_id=linalg.id, to_concept_id=pca.id, relation_type="prerequisite"),
    ]
    assert shared_prerequisites(edges, eigen.id, pca.id) == [linalg.id]


def test_no_shared_prerequisites_returns_empty(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    other_prereq = _concept(db, user.id, "OtherPrereq")
    edges = [ConceptEdge(from_concept_id=other_prereq.id, to_concept_id=a.id, relation_type="prerequisite")]
    assert shared_prerequisites(edges, a.id, b.id) == []


def test_non_prerequisite_edges_are_ignored_for_shared_prerequisites(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    x = _concept(db, user.id, "X")
    # X->A and X->B exist but as "sibling", not "prerequisite" — shouldn't count
    edges = [
        ConceptEdge(from_concept_id=x.id, to_concept_id=a.id, relation_type="sibling"),
        ConceptEdge(from_concept_id=x.id, to_concept_id=b.id, relation_type="sibling"),
    ]
    assert shared_prerequisites(edges, a.id, b.id) == []


def test_graph_distance_direct_edge_is_one():
    edges_adjacency = _build_adjacency([_FakeEdge("a", "b")])
    assert graph_distance(edges_adjacency, "a", "b") == 1


def test_graph_distance_multi_hop():
    edges_adjacency = _build_adjacency([_FakeEdge("a", "m"), _FakeEdge("m", "b")])
    assert graph_distance(edges_adjacency, "a", "b") == 2


def test_graph_distance_same_concept_is_zero():
    edges_adjacency = _build_adjacency([])
    assert graph_distance(edges_adjacency, "a", "a") == 0


def test_graph_distance_none_when_unreachable():
    edges_adjacency = _build_adjacency([_FakeEdge("a", "m")])  # "b" isn't in the graph at all
    assert graph_distance(edges_adjacency, "a", "b") is None


def test_graph_distance_respects_max_depth():
    chain = [_FakeEdge(str(i), str(i + 1)) for i in range(10)]
    adjacency = _build_adjacency(chain)
    assert graph_distance(adjacency, "0", "9", max_depth=3) is None
    assert graph_distance(adjacency, "0", "9", max_depth=20) == 9


class _FakeEdge:
    def __init__(self, from_id, to_id):
        self.from_concept_id = from_id
        self.to_concept_id = to_id
        self.relation_type = "sibling"
