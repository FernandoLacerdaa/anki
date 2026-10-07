"""The concept budget: a long book keeps its central concepts, not its index."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, User
from app.pipeline.concept_budget import apply_concept_budget
from app.tests.conftest import make_study_space


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture()
def space(db):
    user = User(email="t@t.com")
    db.add(user)
    db.commit()
    db.refresh(user)
    return make_study_space(db, user.id, title="Probability")


def _concepts(db, space, names):
    concepts = [Concept(user_id=space.user_id, document_id=space.id, name=n, status="active") for n in names]
    db.add_all(concepts)
    db.commit()
    for c in concepts:
        db.refresh(c)
    return concepts


def _link(db, a, b):
    db.add(ConceptEdge(from_concept_id=a.id, to_concept_id=b.id, relation_type="related"))
    db.commit()


def test_a_space_under_budget_is_untouched(db, space):
    concepts = _concepts(db, space, ["A", "B", "C"])
    ids = [c.id for c in concepts]

    assert apply_concept_budget(db, space.id, ids, budget=40) == ids
    assert db.query(Concept).count() == 3


def test_keeps_the_most_central_concepts_and_discards_the_rest(db, space):
    """`hub` is related to everything, so it is what the document is about and must survive;
    the isolated leaves are what a budget exists to drop."""
    hub, a, b, leaf1, leaf2 = _concepts(db, space, ["hub", "a", "b", "leaf1", "leaf2"])
    _link(db, hub, a)
    _link(db, hub, b)
    _link(db, a, b)

    kept = apply_concept_budget(db, space.id, [c.id for c in (hub, a, b, leaf1, leaf2)], budget=3)

    assert set(kept) == {hub.id, a.id, b.id}
    assert {c.name for c in db.query(Concept).all()} == {"hub", "a", "b"}


def test_discarded_concepts_take_their_edges_with_them(db, space):
    """No edge may be left pointing at a concept that no longer exists."""
    hub, a, b, leaf = _concepts(db, space, ["hub", "a", "b", "leaf"])
    _link(db, hub, a)
    _link(db, hub, b)
    _link(db, leaf, hub)  # leaf has degree 1, the others more — leaf is the one to go

    apply_concept_budget(db, space.id, [c.id for c in (hub, a, b, leaf)], budget=3)

    surviving = {c.id for c in db.query(Concept).all()}
    for edge in db.query(ConceptEdge).all():
        assert edge.from_concept_id in surviving and edge.to_concept_id in surviving


def test_kept_concepts_stay_in_document_order_not_rank_order(db, space):
    """Later stages break ties on document position; reordering here would silently change which
    concept the first lesson is about."""
    first, middle, last = _concepts(db, space, ["first", "middle", "last"])
    _link(db, last, middle)  # `last` and `middle` outrank `first`
    _link(db, last, first)

    kept = apply_concept_budget(db, space.id, [first.id, middle.id, last.id], budget=2)

    # `last` (degree 2) is kept; `first` and `middle` tie at degree 1 and the earlier one wins.
    # Whatever survives, it comes back in the order the document introduced it.
    order = [first.id, middle.id, last.id]
    assert kept == sorted(kept, key=order.index)


def test_never_deletes_another_spaces_concepts(db, space):
    """The cost of a bug in this function must never be another subject's data."""
    other = make_study_space(db, space.user_id, title="Linear Algebra")
    mine = _concepts(db, space, ["p1", "p2", "p3"])
    theirs = Concept(user_id=space.user_id, document_id=other.id, name="eigen", status="active")
    db.add(theirs)
    db.commit()

    # Even if a foreign id is wrongly passed in, it must survive.
    apply_concept_budget(db, space.id, [c.id for c in mine] + [theirs.id], budget=1)

    assert db.get(Concept, theirs.id) is not None


def test_a_budget_of_zero_means_unlimited(db, space):
    concepts = _concepts(db, space, [f"c{i}" for i in range(10)])
    ids = [c.id for c in concepts]
    assert apply_concept_budget(db, space.id, ids, budget=0) == ids
    assert db.query(Concept).count() == 10
