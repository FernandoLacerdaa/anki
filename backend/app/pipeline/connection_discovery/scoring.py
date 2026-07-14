from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import ConceptEdge, ConnectionOpportunity, ReviewState
from app.pipeline.connection_discovery.types import ConnectionCandidatePair
from app.pipeline.student_model.knowledge_state import UNDERSTOOD_PLUS_STATES

SURPRISE_PEAK_SIMILARITY = 0.7  # center of the [0.55, 0.85] discovery band
MAX_GRAPH_DISTANCE_NORMALIZATION = 6.0
MASTERED_PREREQUISITE_THRESHOLD = 0.6


class ConnectionScoringWeights(BaseModel):
    """Every weight named and visible, defaulting to 1.0 — mirrors Milestone2's scoring.py
    pattern ("no hidden weights"), kept as a separate model since this milestone's components
    are distinct from the Learning Orchestrator's."""

    educational_value: float = 1.0
    novelty: float = 1.0
    transfer_learning_potential: float = 1.0
    surprise: float = 1.0
    conceptual_distance: float = 1.0
    graph_distance: float = 1.0
    student_readiness: float = 1.0
    prerequisite_completeness: float = 1.0
    current_curiosity: float = 1.0
    future_usefulness: float = 1.0


DEFAULT_WEIGHTS = ConnectionScoringWeights()


class ConnectionScoreBreakdown(BaseModel):
    candidate: ConnectionCandidatePair
    components: dict[str, float]
    contributions: dict[str, float]
    total_score: float


def _graph_centrality(db: Session, concept_id: str) -> float:
    degree = (
        db.query(ConceptEdge)
        .filter((ConceptEdge.from_concept_id == concept_id) | (ConceptEdge.to_concept_id == concept_id))
        .count()
    )
    return degree / (degree + 3)


def _review_state(db: Session, user_id: str, concept_id: str) -> ReviewState | None:
    return db.query(ReviewState).filter(ReviewState.user_id == user_id, ReviewState.concept_id == concept_id).first()


def _novelty(db: Session, user_id: str, concept_a_id: str, concept_b_id: str) -> float:
    """How unprecedented this pair is relative to prior discovery runs: 1.0 if neither concept
    has appeared in any previously-recorded opportunity, decaying as either gets reused."""
    prior_count = (
        db.query(ConnectionOpportunity)
        .filter(
            (ConnectionOpportunity.concept_a_id.in_([concept_a_id, concept_b_id]))
            | (ConnectionOpportunity.concept_b_id.in_([concept_a_id, concept_b_id]))
        )
        .count()
    )
    return 1.0 / (1 + prior_count)


def score_pair(
    db: Session, user_id: str, pair: ConnectionCandidatePair, weights: ConnectionScoringWeights = DEFAULT_WEIGHTS
) -> ConnectionScoreBreakdown:
    """Pure, deterministic scoring (Step4 Milestone3) — no LLM. Runs on every deterministically
    filtered candidate; only the top-ranked result(s) afterward go to LLM validation."""
    state_a = _review_state(db, user_id, pair.concept_a_id)
    state_b = _review_state(db, user_id, pair.concept_b_id)

    centrality_a = _graph_centrality(db, pair.concept_a_id)
    centrality_b = _graph_centrality(db, pair.concept_b_id)
    mastery_a = state_a.mastery if state_a else 0.0
    mastery_b = state_b.mastery if state_b else 0.0
    transfer_a = state_a.transfer_ability if state_a else 0.0
    transfer_b = state_b.transfer_ability if state_b else 0.0
    curiosity_a = state_a.curiosity if state_a else 0.0
    curiosity_b = state_b.curiosity if state_b else 0.0
    understood_count = sum(
        1
        for state in (state_a, state_b)
        if state is not None and state.knowledge_state in UNDERSTOOD_PLUS_STATES
    )

    mastered_prereqs = 0
    for prereq_id in pair.shared_prerequisite_ids:
        prereq_state = _review_state(db, user_id, prereq_id)
        if prereq_state is not None and prereq_state.mastery >= MASTERED_PREREQUISITE_THRESHOLD:
            mastered_prereqs += 1
    prerequisite_completeness = (
        mastered_prereqs / len(pair.shared_prerequisite_ids) if pair.shared_prerequisite_ids else 0.0
    )

    normalized_graph_distance = (
        1.0 if pair.graph_distance is None else min(pair.graph_distance / MAX_GRAPH_DISTANCE_NORMALIZATION, 1.0)
    )

    components = {
        "educational_value": ((1 - mastery_a) + (1 - mastery_b)) / 2 * max(centrality_a, centrality_b),
        "novelty": _novelty(db, user_id, pair.concept_a_id, pair.concept_b_id),
        "transfer_learning_potential": (transfer_a + transfer_b) / 2,
        "surprise": max(0.0, 1 - abs(pair.embedding_similarity - SURPRISE_PEAK_SIMILARITY) / 0.15),
        "conceptual_distance": 1 - pair.embedding_similarity,
        "graph_distance": normalized_graph_distance,
        "student_readiness": understood_count / 2,
        "prerequisite_completeness": prerequisite_completeness,
        "current_curiosity": (curiosity_a + curiosity_b) / 2,
        "future_usefulness": max(centrality_a, centrality_b),
    }

    contributions = {name: value * getattr(weights, name) for name, value in components.items()}
    total_score = sum(contributions.values())
    return ConnectionScoreBreakdown(candidate=pair, components=components, contributions=contributions, total_score=total_score)
