import json

import structlog
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import ContentItem, NotificationQueueItem
from app.pipeline.generation.adaptive_teacher import generate_teaching_response
from app.pipeline.student_model.service import record_review

logger = structlog.get_logger()

# The interaction vocabulary, mapped onto the Student Model's *existing* response_type contract
# (Step4 Milestone1) — knowledge_state.py and fsrs_engine.py are unmodified. These strings flow
# through `record_review` as pure engagement-log entries (its GRADED_RESPONSE_TYPES check treats any
# unrecognized string as a no-grade signal), so no student-model code is needed to support them.
#
# The set has been pared down to only what asks for more teaching. Removed along the way:
# "Too easy"/"Too difficult"/"Save for later" (cognitive load without educational payoff), and then
# "Dismiss"/"Not relevant" — Dismiss duplicated the watch's native swipe-back gesture, and marking
# something irrelevant changed nothing about what was taught next. Everything that survives is a
# request to be taught differently, which is also why every one of them produces a follow-up.
#
# The value is the follow-up's content_type: None = keep the current one and regenerate with fresh
# context; a string = switch to that content_type.
FOLLOW_UP_CONTENT_TYPE = {
    "teach_me_more": None,
    "show_another_analogy": "analogy",
}

INTERACTION_TO_RESPONSE_TYPE = {
    "teach_me_more": "explain_more",
    "show_another_analogy": "interesting",
}

# Every remaining interaction leaves the notification in the same state — the student engaged with
# it and asked for more — so this is a constant rather than the per-interaction map it used to be.
_RESPONDED = "responded"


class InteractionResult(BaseModel):
    notification_id: str
    status: str
    follow_up_notification_id: str | None = None


async def handle_interaction(db: Session, user_id: str, notification_id: str, interaction_type: str) -> InteractionResult:
    if interaction_type not in INTERACTION_TO_RESPONSE_TYPE:
        raise ValueError(f"Unknown interaction_type: {interaction_type}")

    notification = db.get(NotificationQueueItem, notification_id)
    if notification is None:
        raise ValueError(f"Unknown notification_id: {notification_id}")

    content_item = db.get(ContentItem, notification.content_item_id)
    if content_item is None:
        raise ValueError(f"Notification {notification_id} references a missing content_item")

    response_type = INTERACTION_TO_RESPONSE_TYPE[interaction_type]
    record_review(db, user_id, content_item.concept_id, content_item.id, response_type, None)

    notification.status = _RESPONDED
    db.commit()
    db.refresh(notification)

    # Unconditional: every surviving interaction is a request for more teaching, so each one
    # always produces a follow-up. (This used to be a branch, back when Dismiss existed.)
    follow_up_content_type = FOLLOW_UP_CONTENT_TYPE[interaction_type] or content_item.content_type
    # "Teach me more" must not re-teach the same way it just did. Excluding the strategy the
    # student is responding to is what makes the follow-up a genuine second pass rather than
    # a paraphrase of the first — the same guarantee Skip makes.
    exclude = {content_item.strategy} if content_item.strategy else None
    teaching_response = await generate_teaching_response(
        db, user_id, content_item.concept_id, follow_up_content_type, exclude_strategies=exclude
    )

    follow_up_item = ContentItem(
        concept_id=content_item.concept_id,
        content_type=follow_up_content_type,
        strategy=teaching_response.strategy,
        document_id=content_item.document_id,
        payload=json.dumps({"headline": teaching_response.headline, "blocks": [b.model_dump() for b in teaching_response.blocks]}),
        grounding=teaching_response.grounding,
    )
    db.add(follow_up_item)
    db.flush()

    follow_up_notification = NotificationQueueItem(
        user_id=user_id,
        content_item_id=follow_up_item.id,
        status="queued",
        reason=json.dumps({"why_this": f"Follow-up requested via '{interaction_type}'", "source": interaction_type}),
    )
    db.add(follow_up_notification)
    db.commit()
    db.refresh(follow_up_notification)
    follow_up_id = follow_up_notification.id

    logger.info("notification.interaction", notification_id=notification_id, interaction_type=interaction_type, follow_up_id=follow_up_id)
    return InteractionResult(notification_id=notification.id, status=notification.status, follow_up_notification_id=follow_up_id)
