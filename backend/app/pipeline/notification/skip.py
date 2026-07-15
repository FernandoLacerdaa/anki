"""Skip — "not this; teach me the same material a different way" (OPUS.md Task 4).

Skip is not dismissal. Dismissing says the student is done; skipping says they want another angle
on the same material, immediately. The guarantee that makes it worth pressing a second and a third
time is that what comes back is *substantially different* — a derivation after an intuition, a
hidden assumption after a worked example — never the same explanation reworded.

That guarantee is enforced structurally, not by asking the model to be creative:

1. Every explanation records the strategy that produced it (`ContentItem.strategy`).
2. Skip collects the strategies (and, more importantly, the strategy *families*) the student has
   already been shown for this document.
3. It then serves the most-different unserved opportunity from the pre-generated pool, or, if the
   pool is exhausted, generates a fresh one with those strategies explicitly excluded.

Serving from the pool first is what makes Skip feel instant: the opportunities were already
generated at ingestion time, so the common case costs no LLM call at all.
"""

import json

import structlog
from sqlalchemy.orm import Session

from app.db.models import Concept, ContentItem, NotificationQueueItem
from app.pipeline.generation.adaptive_teacher import generate_teaching_response
from app.pipeline.generation.opportunities import OPPORTUNITY_CONTENT_TYPE
from app.pipeline.generation.strategies import get_strategy
from app.pipeline.student_model.service import record_review

logger = structlog.get_logger()

# A skip is an engagement signal, not a grade: it says nothing about whether the student knows the
# concept, only that this angle on it wasn't what they wanted. `record_review` already treats any
# response_type outside GRADED_RESPONSE_TYPES as a no-grade log entry, so this needs no
# student-model change — the same property that let the FINAL_STEP interactions land without one.
SKIP_RESPONSE_TYPE = "skipped"


def _family_of(strategy_name: str | None) -> str | None:
    if strategy_name is None:
        return None
    strategy = get_strategy(strategy_name)
    return strategy.family if strategy else None


def _document_id_for(db: Session, content_item: ContentItem) -> str | None:
    """The document this explanation came from. Falls back to the concept's source document for
    items written before ContentItem carried one (notification-generated items, pre-OPUS rows)."""
    if content_item.document_id:
        return content_item.document_id
    concept = db.get(Concept, content_item.concept_id)
    return concept.document_id if concept else None


def _served_content_item_ids(db: Session, user_id: str) -> set[str]:
    """Content items the student has already been shown — i.e. any that a notification points at."""
    rows = db.query(NotificationQueueItem.content_item_id).filter(NotificationQueueItem.user_id == user_id).all()
    return {content_item_id for (content_item_id,) in rows}


def _seen_strategies_for_document(db: Session, user_id: str, document_id: str | None) -> set[str]:
    """Strategies already surfaced to this student from this document."""
    if document_id is None:
        return set()
    rows = (
        db.query(ContentItem.strategy)
        .join(NotificationQueueItem, NotificationQueueItem.content_item_id == ContentItem.id)
        .filter(
            NotificationQueueItem.user_id == user_id,
            ContentItem.document_id == document_id,
            ContentItem.strategy.isnot(None),
        )
        .all()
    )
    return {strategy for (strategy,) in rows}


def _pick_most_different(
    candidates: list[ContentItem],
    seen_strategies: set[str],
    current_family: str | None,
) -> ContentItem | None:
    """Of the unserved opportunities, the one that most changes the student's way of thinking.

    Ordered by: a family the student hasn't just seen, then a strategy they haven't seen at all,
    then oldest-first for stability. Sorting (rather than filtering) means Skip always returns
    *something* while it still can — a repeated family is a weaker skip than an exhausted one,
    but it beats telling the student there is nothing left.
    """
    if not candidates:
        return None

    def sort_key(item: ContentItem) -> tuple:
        family = _family_of(item.strategy)
        return (
            family == current_family,  # False (0) sorts first: prefer a different family
            item.strategy in seen_strategies,  # then a strategy not yet seen
            item.created_at or "",
            item.id,
        )

    return sorted(candidates, key=sort_key)[0]


async def skip_notification(db: Session, user_id: str, notification_id: str) -> NotificationQueueItem | None:
    """Marks the current explanation skipped and returns the next, substantially different one.

    Returns None when the material genuinely has no further angle to offer — an honest answer the
    caller can surface, rather than regenerating a near-duplicate to avoid saying so.
    """
    notification = db.get(NotificationQueueItem, notification_id)
    if notification is None:
        raise ValueError(f"Unknown notification_id: {notification_id}")

    content_item = db.get(ContentItem, notification.content_item_id)
    if content_item is None:
        raise ValueError(f"Notification {notification_id} references a missing content_item")

    record_review(db, user_id, content_item.concept_id, content_item.id, SKIP_RESPONSE_TYPE, None)
    notification.status = "skipped"
    db.commit()

    document_id = _document_id_for(db, content_item)
    seen_strategies = _seen_strategies_for_document(db, user_id, document_id)
    if content_item.strategy:
        seen_strategies.add(content_item.strategy)
    current_family = _family_of(content_item.strategy)

    next_item = None
    if document_id is not None:
        served = _served_content_item_ids(db, user_id)
        unserved = [
            item
            for item in db.query(ContentItem)
            .filter(ContentItem.document_id == document_id, ContentItem.content_type == OPPORTUNITY_CONTENT_TYPE)
            .all()
            if item.id not in served
        ]
        next_item = _pick_most_different(unserved, seen_strategies, current_family)

    generated_fresh = False
    if next_item is None:
        # Pool exhausted (or the item predates pre-generation): generate a new angle on the same
        # concept, with every strategy the student has already seen excluded outright.
        response = await generate_teaching_response(
            db,
            user_id,
            content_item.concept_id,
            content_type=OPPORTUNITY_CONTENT_TYPE,
            exclude_strategies=seen_strategies,
        )
        if response.strategy is None:
            # No eligible unseen strategy remains — say so instead of repeating ourselves.
            logger.info("skip.exhausted", notification_id=notification_id, concept_id=content_item.concept_id)
            return None

        next_item = ContentItem(
            concept_id=content_item.concept_id,
            content_type=OPPORTUNITY_CONTENT_TYPE,
            strategy=response.strategy,
            document_id=document_id,
            payload=json.dumps(
                {"headline": response.headline, "blocks": [block.model_dump() for block in response.blocks]}
            ),
            grounding=response.grounding,
        )
        db.add(next_item)
        db.flush()
        generated_fresh = True

    follow_up = NotificationQueueItem(
        user_id=user_id,
        content_item_id=next_item.id,
        status="queued",
        reason=json.dumps(
            {
                "why_now": "You skipped the previous explanation",
                "why_this": f"A different way of thinking about {_family_of(next_item.strategy) or 'this material'}",
                "source": "skip",
                "strategy": next_item.strategy,
                "family": _family_of(next_item.strategy),
                "previous_strategy": content_item.strategy,
                "from_pregenerated_pool": not generated_fresh,
            }
        ),
    )
    db.add(follow_up)
    db.commit()
    db.refresh(follow_up)

    logger.info(
        "skip.served",
        notification_id=notification_id,
        follow_up_id=follow_up.id,
        previous_strategy=content_item.strategy,
        next_strategy=next_item.strategy,
        from_pool=not generated_fresh,
    )
    return follow_up
