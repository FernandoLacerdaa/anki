import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ConnectionOpportunity, ReviewState, User
from app.pipeline.connection_discovery.explanation import build_connection_explanation
from app.pipeline.connection_discovery.scoring import ConnectionScoringWeights, score_pair
from app.pipeline.connection_discovery.types import ConnectionCandidatePair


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


def _pair(a, b, similarity=0.7, shared_prereqs=None, graph_distance=None):
    return ConnectionCandidatePair(
        concept_a_id=a.id,
        concept_a_name=a.name,
        concept_b_id=b.id,
        concept_b_name=b.name,
        embedding_similarity=similarity,
        shared_prerequisite_ids=shared_prereqs or [],
        graph_distance=graph_distance,
    )


def test_surprise_peaks_at_moderate_similarity(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    moderate = score_pair(db, user.id, _pair(a, b, similarity=0.7))
    extreme_low = score_pair(db, user.id, _pair(a, b, similarity=0.55))
    extreme_high = score_pair(db, user.id, _pair(a, b, similarity=0.85))

    assert moderate.components["surprise"] > extreme_low.components["surprise"]
    assert moderate.components["surprise"] > extreme_high.components["surprise"]


def test_conceptual_distance_is_inverse_similarity(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    breakdown = score_pair(db, user.id, _pair(a, b, similarity=0.6))
    assert breakdown.components["conceptual_distance"] == pytest.approx(0.4)


def test_graph_distance_none_scores_as_maximally_distant(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    unreachable = score_pair(db, user.id, _pair(a, b, graph_distance=None))
    close = score_pair(db, user.id, _pair(a, b, graph_distance=1))
    assert unreachable.components["graph_distance"] == 1.0
    assert close.components["graph_distance"] < 1.0


def test_novelty_decreases_as_concepts_reappear_in_prior_opportunities(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    c = _concept(db, user.id, "C")

    fresh = score_pair(db, user.id, _pair(a, b))
    assert fresh.components["novelty"] == 1.0

    db.add(
        ConnectionOpportunity(
            concept_a_id=a.id,
            concept_b_id=c.id,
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

    reused = score_pair(db, user.id, _pair(a, b))
    assert reused.components["novelty"] < fresh.components["novelty"]


def test_prerequisite_completeness_reflects_mastered_shared_prerequisites(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    prereq = _concept(db, user.id, "Prereq")
    db.add(ReviewState(user_id=user.id, concept_id=prereq.id, mastery=0.9, knowledge_state="mastered"))
    db.commit()

    with_mastered_prereq = score_pair(db, user.id, _pair(a, b, shared_prereqs=[prereq.id]))
    assert with_mastered_prereq.components["prerequisite_completeness"] == 1.0

    no_shared_prereqs = score_pair(db, user.id, _pair(a, b, shared_prereqs=[]))
    assert no_shared_prereqs.components["prerequisite_completeness"] == 0.0


def test_educational_value_reflects_low_mastery_and_centrality(db, user):
    isolated_a = _concept(db, user.id, "IsolatedA")
    isolated_b = _concept(db, user.id, "IsolatedB")
    hub_a = _concept(db, user.id, "HubA")
    hub_b = _concept(db, user.id, "HubB")
    hub_neighbor = _concept(db, user.id, "HubNeighbor")
    db.add(ConceptEdge(from_concept_id=hub_a.id, to_concept_id=hub_neighbor.id, relation_type="sibling"))
    db.commit()

    isolated_score = score_pair(db, user.id, _pair(isolated_a, isolated_b))
    hub_score = score_pair(db, user.id, _pair(hub_a, hub_b))
    assert hub_score.components["educational_value"] > isolated_score.components["educational_value"]


def test_weights_visible_and_scale_contributions(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    default_breakdown = score_pair(db, user.id, _pair(a, b))
    boosted = score_pair(db, user.id, _pair(a, b), weights=ConnectionScoringWeights(surprise=5.0))
    assert boosted.contributions["surprise"] == pytest.approx(default_breakdown.contributions["surprise"] * 5)


def test_explanation_top_factors_sorted_by_absolute_contribution(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    breakdown = score_pair(db, user.id, _pair(a, b))
    explanation = build_connection_explanation(breakdown, top_n=3)
    assert len(explanation.top_factors) == 3
    contributions = [abs(f.contribution) for f in explanation.top_factors]
    assert contributions == sorted(contributions, reverse=True)


def test_scoring_is_deterministic_across_repeated_calls(db, user):
    a = _concept(db, user.id, "A")
    b = _concept(db, user.id, "B")
    first = score_pair(db, user.id, _pair(a, b))
    second = score_pair(db, user.id, _pair(a, b))
    assert first.total_score == second.total_score
    assert first.components == second.components
