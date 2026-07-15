import json

import structlog
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import ContentItem, NotificationQueueItem
from app.pipeline.generation.adaptive_teacher import generate_teaching_response
from app.pipeline.student_model.service import record_review

logger = structlog.get_logger()

# FINAL_STEP Part 4's exact interaction vocabulary, mapped onto the Student Model's *existing*
# response_type contract (Step4 Milestone1) rather than extending it — knowledge_state.py and
# fsrs_engine.py are unmodified. Novel strings ("dismissed", "not_relevant", "saved_for_later")
# already flow through `record_review` as pure engagement-log entries (its GRADED_RESPONSE_TYPES
# check already treats any unrecognized string as a no-grade signal), so no student-model code
# changes were needed to support them.
INTERACTION_TO_RESPONSE_TYPE = {
    "dismiss": "dismissed",
    "save_for_later": "saved_for_later",
    "teach_me_more": "explain_more",
    "show_another_analogy": "interesting",
    "too_easy": "knew_it",
    "too_difficult": "didnt_know",
    "not_relevant": "not_relevant",
}

STATUS_FOR_INTERACTION = {
    "dismiss": "dismissed",
    "save_for_later": "saved",
    "teach_me_more": "responded",
    "show_another_analogy": "responded",
    "too_easy": "responded",
    "too_difficult": "responded",
    "not_relevant": "dismissed",
}

# "too_easy" is graded as a fast "knew_it" (biases FSRS toward Good, the closest available
# rating without adding a new Easy-tier response type — see fsrs_engine.py's immutable contract).
_TOO_EASY_RESPONSE_TIME_MS = 500

FOLLOW_UP_CONTENT_TYPE = {
    "teach_me_more": None,  # None = keep the same content_type, just regenerate with fresh context
    "show_another_analogy": "analogy",
}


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
    response_time_ms = _TOO_EASY_RESPONSE_TIME_MS if interaction_type == "too_easy" else None
    record_review(db, user_id, content_item.concept_id, content_item.id, response_type, response_time_ms)

    notification.status = STATUS_FOR_INTERACTION[interaction_type]
    db.commit()
    db.refresh(notification)

    follow_up_id = None
    if interaction_type in FOLLOW_UP_CONTENT_TYPE:
        follow_up_content_type = FOLLOW_UP_CONTENT_TYPE[interaction_type] or content_item.content_type
        # "Teach me more" must not re-teach the same way it just did. Excluding the strategy the
        # student is responding to is what makes the follow-up a genuine second pass rather than
        # a paraphrase of the first — the same guarantee Skip makes, applied to the interaction
        # that most obviously implies it.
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
