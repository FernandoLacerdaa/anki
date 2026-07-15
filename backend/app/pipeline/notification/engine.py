import json

import structlog
from sqlalchemy.orm import Session

from app.db.models import Concept, ContentItem, NotificationQueueItem
from app.pipeline.generation.adaptive_teacher import generate_teaching_response
from app.pipeline.notification.reason import build_notification_reason
from app.pipeline.orchestrator.orchestrator import select_next

logger = structlog.get_logger()


async def generate_notification(db: Session, user_id: str) -> NotificationQueueItem | None:
    """The continuous learning loop's generation half (FINAL_STEP Part 5):
    Learning Orchestrator decision -> Teacher Agent generation -> queued notification, with a
    structured "why now/why this/why for this student" reason attached (Part 4). Returns None
    when the orchestrator has no eligible candidate (matches Milestone2's contract)."""
    decision = select_next(db, user_id)
    if decision is None:
        logger.info("notification.no_candidate")
        return None

    candidate = decision.score.candidate
    teaching_response = await generate_teaching_response(
        db, user_id, candidate.concept_id, candidate.content_type, decision
    )

    concept = db.get(Concept, candidate.concept_id)
    content_item = ContentItem(
        concept_id=candidate.concept_id,
        content_type=candidate.content_type,
        strategy=teaching_response.strategy,
        document_id=concept.document_id if concept else None,
        payload=json.dumps({"headline": teaching_response.headline, "blocks": [b.model_dump() for b in teaching_response.blocks]}),
        grounding=teaching_response.grounding,
    )
    db.add(content_item)
    db.flush()

    notification = NotificationQueueItem(
        user_id=user_id,
        content_item_id=content_item.id,
        status="queued",
        reason=json.dumps(build_notification_reason(decision)),
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)

    logger.info(
        "notification.generated",
        user_id=user_id,
        concept_id=candidate.concept_id,
        content_type=candidate.content_type,
        notification_id=notification.id,
    )
    return notification
