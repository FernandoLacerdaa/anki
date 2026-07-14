from app.db.models import ConceptEdge, ReviewState

GRADED_RESPONSE_TYPES = {"knew_it", "didnt_know"}
DECAYABLE_STATES = {"recognized", "recallable", "recovered", "understood", "connected", "mastered", "teachable"}
BELOW_UNDERSTOOD_STATES = {"unknown", "seen", "recognized", "recallable"}
UNDERSTOOD_PLUS_STATES = {"understood", "connected", "mastered", "teachable"}

# Ordinal progression, used by the scoring function (Step4 Milestone2) to weigh how
# foundational/early a concept's state is. "forgotten"/"recovered" are transitional labels, not
# steady-state rungs, so they're mapped onto the nearest steady rung's ordinal position instead
# of appearing in the main sequence.
STATE_ORDER = ["unknown", "seen", "recognized", "recallable", "understood", "connected", "mastered", "teachable"]
TRANSITIONAL_STATE_ORDINAL = {"forgotten": STATE_ORDER.index("recognized"), "recovered": STATE_ORDER.index("recallable")}


def state_ordinal(knowledge_state: str) -> int:
    if knowledge_state in TRANSITIONAL_STATE_ORDINAL:
        return TRANSITIONAL_STATE_ORDINAL[knowledge_state]
    return STATE_ORDER.index(knowledge_state)

RETRIEVABILITY_FORGET_THRESHOLD = 0.3
RETRIEVABILITY_RECALLABLE_THRESHOLD = 0.7
MATURITY_UNDERSTOOD_THRESHOLD = 0.5
TRANSFER_MASTERED_THRESHOLD = 0.6
STABILITY_MASTERED_DAYS = 30.0


def derive_knowledge_state(
    previous_state: str,
    review_state: ReviewState,
    response_type: str,
    content_type: str,
    has_understood_plus_neighbor: bool,
    pre_review_retrievability: float,
) -> str:
    """Pure function over docs/intelligence-layer-design.md §2's transition table — no LLM,
    no I/O. `review_state`'s FSRS/composite fields must already reflect POST-review values (the
    caller applies the FSRS update and recomputes composites before calling this) — EXCEPT the
    decay check below, which deliberately uses `pre_review_retrievability` (computed from the
    OLD card, before this event's rating was applied): a correct answer after a long gap makes
    post-review retrievability jump back near 1.0, which would hide the very forgetting it
    should reveal."""
    if response_type not in GRADED_RESPONSE_TYPES:
        return previous_state  # engagement-only signal never changes state

    correct = response_type == "knew_it"

    decayed = previous_state in DECAYABLE_STATES and pre_review_retrievability < RETRIEVABILITY_FORGET_THRESHOLD
    if previous_state == "forgotten" or decayed:
        return "recovered" if correct else "forgotten"

    if not correct:
        return "seen" if previous_state == "unknown" else previous_state

    # correct response: progression. "recovered" behaves like "recallable" going forward —
    # it must re-demonstrate understanding/connection/mastery, not skip straight back to its
    # prior peak state.
    effective_previous = "recallable" if previous_state == "recovered" else previous_state

    if effective_previous in ("unknown", "seen"):
        return "recognized"

    if effective_previous == "recognized":
        if review_state.reps >= 2 and review_state.retrievability >= RETRIEVABILITY_RECALLABLE_THRESHOLD:
            return "recallable"
        return "recognized"

    if effective_previous == "recallable":
        if review_state.mental_model_maturity >= MATURITY_UNDERSTOOD_THRESHOLD:
            return "understood"
        return "recallable"

    if effective_previous == "understood":
        if content_type == "connection" and has_understood_plus_neighbor:
            return "connected"
        return "understood"

    if effective_previous == "connected":
        if review_state.transfer_ability >= TRANSFER_MASTERED_THRESHOLD and review_state.stability >= STABILITY_MASTERED_DAYS:
            return "mastered"
        return "connected"

    if effective_previous in ("mastered", "teachable"):
        return effective_previous  # mastered -> teachable deferred: needs explain-it-back grading (Step1 V1)

    return effective_previous


def has_understood_plus_neighbor(db, user_id: str, concept_id: str) -> bool:
    edges = (
        db.query(ConceptEdge)
        .filter((ConceptEdge.from_concept_id == concept_id) | (ConceptEdge.to_concept_id == concept_id))
        .all()
    )
    if not edges:
        return False

    neighbor_ids = [
        edge.to_concept_id if edge.from_concept_id == concept_id else edge.from_concept_id for edge in edges
    ]
    neighbor_states = (
        db.query(ReviewState.knowledge_state)
        .filter(ReviewState.user_id == user_id, ReviewState.concept_id.in_(neighbor_ids))
        .all()
    )
    return any(state in UNDERSTOOD_PLUS_STATES for (state,) in neighbor_states)
