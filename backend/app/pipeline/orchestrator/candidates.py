from datetime import datetime

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.time_utils import ensure_aware
from app.db.models import Concept, ReviewState
from app.pipeline.student_model.knowledge_state import UNDERSTOOD_PLUS_STATES, has_understood_plus_neighbor

# Milestone2's candidate list, mapped onto the content_types the Content Generation Agent
# (Step2/3) already knows how to render. "challenge" has no generator yet (Step1 roadmap V1) —
# it can still be a valid *candidate* here since this milestone only decides WHAT to show next,
# never generates it (Teacher Agent's job, explicitly out of scope for this milestone).
ANALOGY_ELIGIBLE_STATES = {"recognized", "recallable"}
CHALLENGE_ELIGIBLE_STATES = {"connected", "mastered"}


class Candidate(BaseModel):
    concept_id: str
    concept_name: str
    content_type: str
    source: str  # review | new_concept | insight | connection | analogy | challenge | misconception_correction
    knowledge_state: str


def generate_candidates(db: Session, user_id: str, now: datetime, study_space_id: str | None = None) -> list[Candidate]:
    """Deterministic candidate generation (Step4 Milestone2) — pure SQL/graph queries over
    Milestone1's student model, no LLM involved. A concept can produce zero, one, or several
    candidates across categories; the scorer (scoring.py) decides which one wins.

    `study_space_id` scopes the whole decision to one Study Space (IMPROVEMENTS.md): the student
    chose what to study, so the orchestrator only ever reasons over that space's concepts. Omitted
    only by legacy callers that predate spaces (they still see the full graph)."""
    concept_query = db.query(Concept).filter(Concept.user_id == user_id)
    if study_space_id is not None:
        concept_query = concept_query.filter(Concept.document_id == study_space_id)
    concepts = concept_query.all()
    review_states = {rs.concept_id: rs for rs in db.query(ReviewState).filter(ReviewState.user_id == user_id).all()}

    candidates: list[Candidate] = []
    for concept in concepts:
        review_state = review_states.get(concept.id)

        # A concept is "still new" when it has no review state OR has one that never got graded.
        # The `state == "unknown"` half is load-bearing: engagement-only signals ("teach me more",
        # "another analogy", "skip") create a ReviewState but deliberately leave the state at
        # "unknown" (they say nothing about whether the student knows it). Keying only off
        # `review_state is None` meant the first such tap created a row, and from then on the
        # concept matched no branch below and produced ZERO candidates — silently dropping out of
        # the orchestrator's rotation forever. Since the watch's grading chips were removed,
        # nothing would ever have graded it back into eligibility, so the app would progressively
        # stop teaching the very concepts the student engaged with most.
        if review_state is None or review_state.knowledge_state == "unknown":
            candidates.append(
                Candidate(
                    concept_id=concept.id,
                    concept_name=concept.name,
                    content_type="recall",
                    source="new_concept",
                    knowledge_state="unknown",
                )
            )
            continue

        # Past the guard above, the state is always a real, graded one — never "unknown".
        state = review_state.knowledge_state

        due_at = ensure_aware(review_state.due_at)
        if due_at is None or due_at <= now:
            candidates.append(
                Candidate(
                    concept_id=concept.id, concept_name=concept.name, content_type="recall", source="review", knowledge_state=state
                )
            )

        if state in UNDERSTOOD_PLUS_STATES:
            candidates.append(
                Candidate(
                    concept_id=concept.id, concept_name=concept.name, content_type="insight", source="insight", knowledge_state=state
                )
            )

        if state == "understood" and has_understood_plus_neighbor(db, user_id, concept.id):
            candidates.append(
                Candidate(
                    concept_id=concept.id,
                    concept_name=concept.name,
                    content_type="connection",
                    source="connection",
                    knowledge_state=state,
                )
            )

        if state in ANALOGY_ELIGIBLE_STATES:
            candidates.append(
                Candidate(
                    concept_id=concept.id, concept_name=concept.name, content_type="analogy", source="analogy", knowledge_state=state
                )
            )

        if state in CHALLENGE_ELIGIBLE_STATES:
            candidates.append(
                Candidate(
                    concept_id=concept.id,
                    concept_name=concept.name,
                    content_type="challenge",
                    source="challenge",
                    knowledge_state=state,
                )
            )

        if review_state.misconception_pressure > 0:
            candidates.append(
                Candidate(
                    concept_id=concept.id,
                    concept_name=concept.name,
                    content_type="common_mistake",
                    source="misconception_correction",
                    knowledge_state=state,
                )
            )

    return candidates
