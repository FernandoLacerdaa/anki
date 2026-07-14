from datetime import datetime, timezone

import structlog
from sqlalchemy.orm import Session

from app.db.models import ContentItem, ReviewLog, ReviewState
from app.pipeline.student_model import composites
from app.pipeline.student_model.fsrs_engine import apply_review, get_current_retrievability
from app.pipeline.student_model.knowledge_state import derive_knowledge_state, has_understood_plus_neighbor

logger = structlog.get_logger()

BELOW_UNDERSTOOD_STATES = {"unknown", "seen", "recognized", "recallable"}


def _get_or_create_review_state(db: Session, user_id: str, concept_id: str) -> ReviewState:
    review_state = (
        db.query(ReviewState).filter(ReviewState.user_id == user_id, ReviewState.concept_id == concept_id).first()
    )
    if review_state is None:
        review_state = ReviewState(user_id=user_id, concept_id=concept_id)
        db.add(review_state)
        db.flush()  # populate column defaults (fsrs_state, mastery, knowledge_state, ...) now
    return review_state


def record_review(
    db: Session,
    user_id: str,
    concept_id: str,
    content_item_id: str,
    response_type: str,
    response_time_ms: int | None = None,
    now: datetime | None = None,
) -> ReviewState:
    """The single entrypoint for turning a review response into updated student-model state —
    docs/intelligence-layer-design.md §1-2 (Step4 Milestone 1). Order matters: FSRS update,
    then log the event, then recompute composites (which query the log we just wrote), then
    derive knowledge_state from the now-current composites."""
    now = now or datetime.now(timezone.utc)

    content_item = db.get(ContentItem, content_item_id)
    if content_item is None:
        raise ValueError(f"Unknown content_item_id: {content_item_id}")
    content_type = content_item.content_type

    review_state = _get_or_create_review_state(db, user_id, concept_id)
    previous_state = review_state.knowledge_state
    pre_review_retrievability = get_current_retrievability(review_state, now)

    apply_review(review_state, response_type, response_time_ms, now)

    db.add(
        ReviewLog(
            user_id=user_id,
            concept_id=concept_id,
            content_item_id=content_item_id,
            response_type=response_type,
            response_time_ms=response_time_ms,
        )
    )
    db.flush()  # the composite queries below must see the log row we just added

    review_state.mental_model_maturity = composites.compute_mental_model_maturity(db, user_id, concept_id)
    review_state.transfer_ability = composites.compute_transfer_ability(db, user_id, concept_id)
    review_state.confidence = composites.compute_confidence(db, user_id, concept_id)
    review_state.curiosity = composites.compute_curiosity(db, user_id, concept_id)
    review_state.concept_confusion = composites.compute_concept_confusion(db, user_id, concept_id)
    review_state.misconception_pressure = composites.compute_misconception_pressure(db, user_id, concept_id)
    review_state.mastery = composites.compute_mastery(
        review_state.retrievability, review_state.mental_model_maturity, review_state.transfer_ability
    )
    review_state.misconceived = review_state.misconception_pressure > 0

    if previous_state in BELOW_UNDERSTOOD_STATES:
        distinct_content_types = {
            ct
            for (ct,) in db.query(ContentItem.content_type)
            .join(ReviewLog, ReviewLog.content_item_id == ContentItem.id)
            .filter(ReviewLog.user_id == user_id, ReviewLog.concept_id == concept_id)
            .distinct()
            .all()
        }
        review_state.explanation_attempts = len(distinct_content_types)

    neighbor_understood = has_understood_plus_neighbor(db, user_id, concept_id)
    review_state.knowledge_state = derive_knowledge_state(
        previous_state, review_state, response_type, content_type, neighbor_understood, pre_review_retrievability
    )

    db.commit()
    logger.info(
        "student_model.review_recorded",
        user_id=user_id,
        concept_id=concept_id,
        response_type=response_type,
        previous_state=previous_state,
        new_state=review_state.knowledge_state,
        mastery=round(review_state.mastery, 3),
    )
    return review_state
