from app.pipeline.orchestrator.orchestrator import OrchestratorDecision

# Maps a scoring factor to which of the three questions it best answers — pure templating over
# the orchestrator's already-computed explanation (Milestone2), not a new inference. This is how
# FINAL_STEP Part 4's "why now / why this / why for this student" gets answered for free instead
# of needing a separate LLM call per notification.
_WHY_NOW_FACTORS = {"time_since_last_interaction", "retention_benefit", "novelty"}
_WHY_THIS_FACTORS = {"connection_potential", "expected_learning_gain", "concept_maturity", "knowledge_state"}
_WHY_FOR_STUDENT_FACTORS = {"current_mastery", "curiosity", "transfer_potential", "cognitive_load"}


def _pick(factors: list, wanted: set[str], fallback: str) -> str:
    """Picks the MOST INFLUENTIAL factor in `wanted`, not just the first one that happens to
    appear in `factors`' fixed insertion order (components are stored in a fixed declaration
    order, not sorted by contribution — a plain `next()` over that order would silently prefer
    whichever wanted factor comes first in scoring.py's dict literal, regardless of whether it
    actually drove the decision). This was a real bug caught during the Part 10 review: e.g.
    "why_now" could report `time_since_last_interaction` even when `novelty` or
    `retention_benefit` had a far larger contribution, just because of dict ordering."""
    candidates = [f for f in factors if f.factor in wanted]
    if not candidates:
        return fallback
    return max(candidates, key=lambda f: abs(f.contribution)).label


def build_notification_reason(decision: OrchestratorDecision) -> dict:
    """Structured, machine-readable answer to Part 4's three required questions — every field
    traces directly to the orchestrator's score breakdown, not a post-hoc rationalization."""
    factors = decision.explanation.all_factors
    concept_name = decision.score.candidate.concept_name
    content_type = decision.score.candidate.content_type

    return {
        "why_now": _pick(factors, _WHY_NOW_FACTORS, f"It's a good moment to revisit {concept_name}."),
        "why_this": _pick(factors, _WHY_THIS_FACTORS, f"{concept_name} ({content_type}) is the highest-scoring opportunity right now."),
        "why_for_this_student": _pick(
            factors, _WHY_FOR_STUDENT_FACTORS, f"This matches your current understanding of {concept_name}."
        ),
        "concept_name": concept_name,
        "content_type": content_type,
        "source": decision.score.candidate.source,
        "top_factors": [f.label for f in decision.explanation.top_factors],
        "total_score": decision.explanation.total_score,
    }
