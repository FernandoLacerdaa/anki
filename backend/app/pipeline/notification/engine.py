import json
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Concept, ContentItem, Document, NotificationQueueItem
from app.pipeline.generation.adaptive_teacher import generate_teaching_response
from app.pipeline.generation.opportunities import OPPORTUNITY_CONTENT_TYPE, maybe_schedule_refill
from app.pipeline.notification.reason import build_notification_reason
from app.pipeline.orchestrator.orchestrator import rank_candidates, select_next

logger = structlog.get_logger()


def _touch_last_studied(db: Session, study_space_id: str | None) -> None:
    if study_space_id is None:
        return
    document = db.get(Document, study_space_id)
    if document is not None:
        document.last_studied_at = datetime.now(timezone.utc)


async def serve_next_notification(
    db: Session, user_id: str, study_space_id: str, task_queue=None
) -> NotificationQueueItem | None:
    """The watch's "teach me next" — precompute-first, NO synchronous LLM call in the common case
    (IMPROVEMENTS.md: the watch must never feel like it's waiting for AI).

    The orchestrator ranks candidates deterministically (fast, pure SQL). We then serve the
    highest-ranked concept that already has an unserved, pre-generated teaching opportunity in the
    pool. That is an instant DB read wrapped in a notification — the professor "already knows what
    to teach next". Only if none of the ranked concepts has a pooled opportunity do we fall back to
    generating one live (~3s).

    Serving also tops the pool up in the background when it runs low (`task_queue`). Without that,
    the pool only ever filled at ingestion: normal use drained it and *every* subsequent lesson
    took the 3s live path forever. The student never waits for the refill — it is scheduled after
    their content is already on the way back.
    """
    ranked = rank_candidates(db, user_id, study_space_id)
    if not ranked:
        logger.info("notification.no_candidate", study_space_id=study_space_id)
        return None

    ranked_concept_ids = list(dict.fromkeys(b.candidate.concept_id for b in ranked))  # dedup, keep order

    # Every UNSERVED pooled opportunity for the ranked concepts, in one query. The anti-join does
    # the "unserved" filter in the database: the previous version loaded every notification the
    # student had ever received into a Python set, which grew without bound and made this hot path
    # slower the more they studied.
    already_served = select(NotificationQueueItem.id).where(
        NotificationQueueItem.content_item_id == ContentItem.id,
        NotificationQueueItem.user_id == user_id,
    )
    unserved = (
        db.query(ContentItem)
        .filter(
            ContentItem.concept_id.in_(ranked_concept_ids),
            ContentItem.content_type == OPPORTUNITY_CONTENT_TYPE,
            ~already_served.exists(),
        )
        .all()
    )
    rank_of = {concept_id: index for index, concept_id in enumerate(ranked_concept_ids)}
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
        # We just consumed one. Top up in the background if that dropped us low — after the commit,
        # so the student's lesson is already secured and they never wait on this.
        maybe_schedule_refill(db, user_id, study_space_id, task_queue)
        logger.info(
            "notification.served_precomputed",
            user_id=user_id,
            concept_id=item.concept_id,
            notification_id=notification.id,
            study_space_id=study_space_id,
        )
        return notification

    # Pool empty for every ranked concept — generate live (~3s) so the student still gets taught,
    # and refill so the NEXT request is instant again. Reaching here is the symptom of an
    # exhausted pool; the refill is what stops it from being permanent.
    logger.info("notification.pool_empty_generating_live", study_space_id=study_space_id)
    notification = await generate_notification(db, user_id, study_space_id=study_space_id)
    maybe_schedule_refill(db, user_id, study_space_id, task_queue)
    return notification


async def generate_notification(
    db: Session, user_id: str, study_space_id: str
) -> NotificationQueueItem | None:
    """The live-generation path: orchestrator decision -> Teacher Agent generation -> queued
    notification, with a structured "why now/why this/why for this student" reason (Part 4).

    This is now the FALLBACK for `serve_next_notification` (used when the precomputed pool is
    empty) and the path the background worker uses to keep the pool warm — deliberately kept off
    the interactive watch path where it can, since it makes a synchronous LLM call.

    `study_space_id` is required (NEW_STRUCTURE.MD §5). It was optional, and omitting it produced a
    lesson chosen from every subject the student had ever uploaded — a Probability session could
    open with an Economics concept. Teaching always happens inside one Study Space."""
    decision = select_next(db, user_id, study_space_id)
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
