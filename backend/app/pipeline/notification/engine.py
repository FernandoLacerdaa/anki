import json
from datetime import datetime, timezone

import structlog
from sqlalchemy.orm import Session

from app.db.models import Concept, ContentItem, Document, NotificationQueueItem
from app.pipeline.generation.adaptive_teacher import generate_teaching_response
from app.pipeline.generation.opportunities import OPPORTUNITY_CONTENT_TYPE
from app.pipeline.notification.reason import build_notification_reason
from app.pipeline.orchestrator.orchestrator import rank_candidates, select_next

logger = structlog.get_logger()


def _touch_last_studied(db: Session, study_space_id: str | None) -> None:
    if study_space_id is None:
        return
    document = db.get(Document, study_space_id)
    if document is not None:
        document.last_studied_at = datetime.now(timezone.utc)


def _served_content_item_ids(db: Session, user_id: str) -> set[str]:
    rows = db.query(NotificationQueueItem.content_item_id).filter(NotificationQueueItem.user_id == user_id).all()
    return {content_item_id for (content_item_id,) in rows}


async def serve_next_notification(
    db: Session, user_id: str, study_space_id: str | None = None
) -> NotificationQueueItem | None:
    """The watch's "teach me next" — precompute-first, NO synchronous LLM call in the common case
    (IMPROVEMENTS.md: the watch must never feel like it's waiting for AI).

    The orchestrator ranks candidates deterministically (fast, pure SQL). We then serve the
    highest-ranked concept that already has an unserved, pre-generated teaching opportunity in the
    pool (built at ingestion / by the background worker). That is an instant DB read wrapped in a
    notification — the professor "already knows what to teach next". Only if none of the ranked
    concepts has a pooled opportunity do we fall back to generating one live.
    """
    ranked = rank_candidates(db, user_id, study_space_id=study_space_id)
    if not ranked:
        logger.info("notification.no_candidate", study_space_id=study_space_id)
        return None

    served = _served_content_item_ids(db, user_id)
    ranked_concept_ids = list(dict.fromkeys(b.candidate.concept_id for b in ranked))  # dedup, keep order

    # Pull every unserved pooled opportunity for the ranked concepts in one query, then pick the
    # one whose concept ranks highest — one round trip, no per-concept queries, no LLM.
    pooled = (
        db.query(ContentItem)
        .filter(
            ContentItem.concept_id.in_(ranked_concept_ids),
            ContentItem.content_type == OPPORTUNITY_CONTENT_TYPE,
        )
        .all()
    )
    rank_of = {concept_id: index for index, concept_id in enumerate(ranked_concept_ids)}
    unserved = [item for item in pooled if item.id not in served]
    unserved.sort(key=lambda item: (rank_of.get(item.concept_id, 1_000_000), item.created_at or "", item.id))

    if unserved:
        item = unserved[0]
        winner = next(b for b in ranked if b.candidate.concept_id == item.concept_id)
        from app.pipeline.orchestrator.explanation import build_explanation
        from app.pipeline.orchestrator.orchestrator import OrchestratorDecision

        decision = OrchestratorDecision(
            score=winner, explanation=build_explanation(winner), metadata={"source": winner.candidate.source}
        )
        notification = NotificationQueueItem(
            user_id=user_id,
            content_item_id=item.id,
            status="queued",
            reason=json.dumps(build_notification_reason(decision) | {"served_from": "precomputed_pool"}),
        )
        db.add(notification)
        _touch_last_studied(db, study_space_id)
        db.commit()
        db.refresh(notification)
        logger.info(
            "notification.served_precomputed",
            user_id=user_id,
            concept_id=item.concept_id,
            notification_id=notification.id,
            study_space_id=study_space_id,
        )
        return notification

    # Pool empty for every ranked concept — generate live (slow path).
    logger.info("notification.pool_empty_generating_live", study_space_id=study_space_id)
    return await generate_notification(db, user_id, study_space_id=study_space_id)


async def generate_notification(
    db: Session, user_id: str, study_space_id: str | None = None
) -> NotificationQueueItem | None:
    """The live-generation path: orchestrator decision -> Teacher Agent generation -> queued
    notification, with a structured "why now/why this/why for this student" reason (Part 4).

    This is now the FALLBACK for `serve_next_notification` (used when the precomputed pool is
    empty) and the path the background worker uses to keep the pool warm — deliberately kept off
    the interactive watch path where it can, since it makes a synchronous LLM call."""
    decision = select_next(db, user_id, study_space_id=study_space_id)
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
    _touch_last_studied(db, study_space_id)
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
