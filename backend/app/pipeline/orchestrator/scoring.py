from datetime import datetime, timezone

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.time_utils import ensure_aware
from app.db.models import ConceptEdge, ContentItem, ReviewLog, ReviewState
from app.pipeline.orchestrator.candidates import Candidate
from app.pipeline.student_model.composites import compute_cognitive_load
from app.pipeline.student_model.knowledge_state import STATE_ORDER, UNDERSTOOD_PLUS_STATES, state_ordinal

TRANSFER_TARGET = 1.0
TIME_SINCE_INTERACTION_CAP_DAYS = 30.0


class ScoringWeights(BaseModel):
    """Every weight is named and defaults to 1.0 (equal contribution) — per Milestone2's "avoid
    hidden weights" instruction, there is no factor influencing the score that isn't listed here
    and visible in the resulting ScoreBreakdown."""

    expected_learning_gain: float = 1.0
    novelty: float = 1.0
    retention_benefit: float = 1.0
    transfer_potential: float = 1.0
    connection_potential: float = 1.0
    curiosity: float = 1.0
    cognitive_load: float = 1.0  # subtracted, not added
    current_mastery: float = 1.0  # contributes as (1 - mastery): prefer less-mastered concepts
    time_since_last_interaction: float = 1.0
    knowledge_state: float = 1.0  # contributes as ordinal-progress: prefer earlier/foundational states
    concept_maturity: float = 1.0  # contributes as (1 - maturity): prefer concepts needing broader practice


DEFAULT_WEIGHTS = ScoringWeights()


class ScoreBreakdown(BaseModel):
    candidate: Candidate
    components: dict[str, float]  # raw, unweighted signal per named factor, always 0-1
    contributions: dict[str, float]  # signed, weighted contribution per factor
    total_score: float


def _graph_centrality(db: Session, concept_id: str) -> float:
    degree = (
        db.query(ConceptEdge)
        .filter((ConceptEdge.from_concept_id == concept_id) | (ConceptEdge.to_concept_id == concept_id))
        .count()
    )
    return degree / (degree + 3)  # soft-normalized to [0, 1), no global pass needed


def _connection_potential(db: Session, user_id: str, concept_id: str) -> float:
    edges = (
        db.query(ConceptEdge)
        .filter((ConceptEdge.from_concept_id == concept_id) | (ConceptEdge.to_concept_id == concept_id))
        .all()
    )
    if not edges:
        return 0.0
    neighbor_ids = [e.to_concept_id if e.from_concept_id == concept_id else e.from_concept_id for e in edges]
    count = (
        db.query(ReviewState)
        .filter(ReviewState.user_id == user_id, ReviewState.concept_id.in_(neighbor_ids), ReviewState.knowledge_state.in_(UNDERSTOOD_PLUS_STATES))
        .count()
    )
    return count / (count + 2)


def _novelty(db: Session, user_id: str, concept_id: str, content_type: str) -> float:
    times_served = (
        db.query(ReviewLog)
        .join(ContentItem, ReviewLog.content_item_id == ContentItem.id)
        .filter(ReviewLog.user_id == user_id, ReviewLog.concept_id == concept_id, ContentItem.content_type == content_type)
        .count()
    )
    return 1.0 / (1 + times_served)


def score_candidate(
    db: Session,
    user_id: str,
    candidate: Candidate,
    now: datetime | None = None,
    weights: ScoringWeights = DEFAULT_WEIGHTS,
    cognitive_load: float | None = None,
) -> ScoreBreakdown:
    """Pure, deterministic scoring (Step4 Milestone2, docs/intelligence-layer-design.md §4) —
    no LLM. `cognitive_load` is accepted as a parameter (rather than recomputed per candidate)
    since it's a single global signal for this scoring pass, not per-candidate — pass it in
    once from the orchestrator so every candidate in a batch is scored against the same value."""
    now = now or datetime.now(timezone.utc)
    review_state = (
        db.query(ReviewState).filter(ReviewState.user_id == user_id, ReviewState.concept_id == candidate.concept_id).first()
    )
    if cognitive_load is None:
        cognitive_load = compute_cognitive_load(db, user_id)

    mastery = review_state.mastery if review_state else 0.0
    retrievability = review_state.retrievability if review_state else 0.0
    transfer_ability = review_state.transfer_ability if review_state else 0.0
    maturity = review_state.mental_model_maturity if review_state else 0.0
    curiosity = review_state.curiosity if review_state else 0.0
    last_reviewed_at = ensure_aware(review_state.last_reviewed_at) if review_state else None

    components = {
        "expected_learning_gain": (1 - mastery) * _graph_centrality(db, candidate.concept_id),
        "novelty": _novelty(db, user_id, candidate.concept_id, candidate.content_type),
        "retention_benefit": 1 - retrievability,
        "transfer_potential": max(0.0, TRANSFER_TARGET - transfer_ability),
        "connection_potential": _connection_potential(db, user_id, candidate.concept_id),
        "curiosity": curiosity,
        "cognitive_load": cognitive_load,
        "current_mastery": 1 - mastery,
        "time_since_last_interaction": (
            0.0 if last_reviewed_at is None else min((now - last_reviewed_at).days / TIME_SINCE_INTERACTION_CAP_DAYS, 1.0)
        ),
        "knowledge_state": 1 - (state_ordinal(candidate.knowledge_state) / (len(STATE_ORDER) - 1)),
        "concept_maturity": 1 - maturity,
    }

    contributions = {name: value * getattr(weights, name) for name, value in components.items() if name != "cognitive_load"}
    contributions["cognitive_load"] = -components["cognitive_load"] * weights.cognitive_load

    total_score = sum(contributions.values())
    return ScoreBreakdown(candidate=candidate, components=components, contributions=contributions, total_score=total_score)
