from datetime import datetime, timezone

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.pipeline.orchestrator.candidates import generate_candidates
from app.pipeline.orchestrator.explanation import Explanation, build_explanation
from app.pipeline.orchestrator.scoring import ScoreBreakdown, ScoringWeights, score_candidate
from app.pipeline.student_model.composites import compute_cognitive_load


class OrchestratorDecision(BaseModel):
    score: ScoreBreakdown
    explanation: Explanation
    metadata: dict


def rank_candidates(
    db: Session,
    user_id: str,
    study_space_id: str,
    now: datetime | None = None,
    weights: ScoringWeights | None = None,
) -> list[ScoreBreakdown]:
    """Deterministic candidate generation + scoring, sorted highest-to-lowest. Ties break on
    (concept_id, content_type) — an arbitrary but *stable* key — so identical inputs always
    produce an identical order, per Milestone2's determinism requirement, regardless of
    incidental DB row-return order.

    `study_space_id` is required: it IS the learning boundary (NEW_STRUCTURE.MD §5), and the
    orchestrator never reasons across Study Spaces."""
    now = now or datetime.now(timezone.utc)
    weights = weights or ScoringWeights()

    candidates = generate_candidates(db, user_id, now, study_space_id)
    cognitive_load = compute_cognitive_load(db, user_id)

    breakdowns = [score_candidate(db, user_id, candidate, now, weights, cognitive_load) for candidate in candidates]
    breakdowns.sort(key=lambda b: (-b.total_score, b.candidate.concept_id, b.candidate.content_type))
    return breakdowns


def select_next(
    db: Session,
    user_id: str,
    study_space_id: str,
    now: datetime | None = None,
    weights: ScoringWeights | None = None,
) -> OrchestratorDecision | None:
    """The orchestrator's single entrypoint (Step4 Milestone2): decides WHAT to teach next, inside
    ONE Study Space. Never generates content — that's the Teacher Agent's job (Step2/3), untouched
    here. One Study Space is one coherent learning world; the decision never leaves it."""
    now = now or datetime.now(timezone.utc)
    ranked = rank_candidates(db, user_id, study_space_id, now, weights)
    if not ranked:
        return None

    winner = ranked[0]
    return OrchestratorDecision(
        score=winner,
        explanation=build_explanation(winner),
        metadata={
            "decided_at": now.isoformat(),
            "candidates_considered": len(ranked),
            "source": winner.candidate.source,
        },
    )
