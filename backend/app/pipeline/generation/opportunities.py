"""Turns one processed document into a *collection* of educational opportunities (OPUS.md Task 3).

Before this, ingestion ended with exactly one insight, for the single highest-degree concept —
so a 40-page lecture on estimation produced one paragraph, and every other formula, derivation
and misconception in it was invisible until the student happened to review that concept later.

The opportunities generated here are the pool that Skip (Task 4) draws from and that the Learning
Orchestrator can select among: pre-computed, persisted, and — the part that matters — deliberately
*different from each other*. Diversity is enforced twice: within a concept (the strategy selector
already penalizes reusing a strategy or family on the same concept) and across the document (this
module carries an exclusion set from one generation to the next, so the document as a whole spans
several ways of thinking instead of applying the single best-fitting strategy to everything).

Cost is bounded and visible: one LLM call per opportunity, `opportunities_per_document` of them,
default 5. This is the only place in the pipeline whose token cost scales with a config knob, so
it is stated plainly rather than buried.
"""

import asyncio
import json
import threading

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.concurrency import map_bounded
from app.db.base import SessionLocal
from app.db.models import Concept, ContentItem, NotificationQueueItem
from app.pipeline.generation.adaptive_teacher import generate_teaching_response
from app.pipeline.generation.strategies import get_strategy
from app.pipeline.generation.strategy_selector import select_strategy
from app.pipeline.generation.teacher_agent import rank_concepts_by_degree

logger = structlog.get_logger()

# The content_type recorded for a pre-generated opportunity. It is deliberately NOT "insight":
# `/documents/{id}/insights` and its {title, body} payload shape are Step 3's contract, and the
# opportunity payload is {headline, blocks}. Keeping them as separate content_types means neither
# API has to guess which shape it is holding.
OPPORTUNITY_CONTENT_TYPE = "opportunity"

# Study spaces with a refill currently running. Without this, tapping "next" three times in quick
# succession would enqueue three refills for the same space and pay 3x the tokens for one top-up.
# In-process only, which matches the inline queue (refills run in the API process); the job also
# re-checks the pool against the DB before spending anything, so a racing refill from another
# process is caught there rather than relying on this set alone.
_refills_in_flight: set[str] = set()
_refill_lock = threading.Lock()


def count_unserved_opportunities(db: Session, user_id: str, study_space_id: str) -> int:
    """How many pre-generated lessons this space can still serve instantly.

    A NOT EXISTS anti-join, deliberately: the obvious version loads every notification's
    content_item_id into a Python set, which grows without bound as the student studies and turns a
    hot path into an ever-slower full scan. This asks the database the actual question and returns
    one integer."""
    served = select(NotificationQueueItem.id).where(
        NotificationQueueItem.content_item_id == ContentItem.id,
        NotificationQueueItem.user_id == user_id,
    )
    return (
        db.query(ContentItem)
        .filter(
            ContentItem.document_id == study_space_id,
            ContentItem.content_type == OPPORTUNITY_CONTENT_TYPE,
            ~served.exists(),
        )
        .count()
    )


def refill_study_space_pool(study_space_id: str, user_id: str) -> None:
    """Background top-up for one study space's opportunity pool.

    Runs on the task queue (never in the request), owns its own session because it runs on a worker
    thread, and is safe to enqueue speculatively: it re-checks the pool first and does nothing if
    another refill already topped it up. Failure is logged, never raised — the student's lesson has
    already been served by the time this runs, so a failed refill costs nothing but a later live
    generation."""
    settings = get_settings()
    db = SessionLocal()
    log = logger.bind(study_space_id=study_space_id)
    try:
        # Re-check against the DB, not the in-flight set: this is what makes the job idempotent
        # even if two processes (API + worker) both decide a refill is needed.
        current = count_unserved_opportunities(db, user_id, study_space_id)
        needed = settings.opportunities_per_document - current
        if needed <= 0:
            log.info("pool.refill_skipped_already_full", unserved=current)
            return

        concept_ids = [
            concept_id
            for (concept_id,) in db.query(Concept.id)
            .filter(Concept.document_id == study_space_id, Concept.status == "active")
            .all()
        ]
        if not concept_ids:
            log.info("pool.refill_skipped_no_concepts")
            return

        created = asyncio.run(
            generate_document_opportunities(db, user_id, study_space_id, concept_ids, limit=needed)
        )
        db.commit()
        log.info("pool.refilled", generated=len(created), was=current, target=settings.opportunities_per_document)
    except Exception as exc:  # noqa: BLE001 - a failed refill must never surface to the student
        db.rollback()
        log.error("pool.refill_failed", error=str(exc))
    finally:
        db.close()
        with _refill_lock:
            _refills_in_flight.discard(study_space_id)


def maybe_schedule_refill(db: Session, user_id: str, study_space_id: str | None, task_queue) -> bool:
    """Top the pool up in the background if it is running low. Called right after a lesson is
    served, so the student never waits for it. Returns whether a refill was scheduled (for tests
    and logging). Cheap by design: one COUNT, and only when a space is in play."""
    if study_space_id is None or task_queue is None:
        return False

    settings = get_settings()
    if settings.opportunities_per_document <= 0:
        return False  # pre-generation disabled entirely

    remaining = count_unserved_opportunities(db, user_id, study_space_id)
    if remaining >= settings.opportunity_pool_min:
        return False

    with _refill_lock:
        if study_space_id in _refills_in_flight:
            return False  # a top-up is already on its way; don't pay for it twice
        _refills_in_flight.add(study_space_id)

    try:
        task_queue.enqueue(refill_study_space_pool, study_space_id, user_id)
    except Exception:  # noqa: BLE001 - if we can't enqueue, drop the claim so a later call retries
        with _refill_lock:
            _refills_in_flight.discard(study_space_id)
        raise

    logger.info("pool.refill_scheduled", study_space_id=study_space_id, remaining=remaining)
    return True


async def generate_document_opportunities(
    db: Session,
    user_id: str,
    document_id: str,
    concept_ids: list[str],
    limit: int | None = None,
) -> list[ContentItem]:
    """Generates up to `limit` deliberately-different teaching opportunities for one document.

    Concepts are visited highest-graph-degree first (what the document is most *about*), and a
    strategy already used elsewhere in this same document is excluded from the next choice, so
    the collection spans perspectives rather than repeating the single best-fitting one. Returns
    the persisted items; the caller commits.
    """
    limit = limit if limit is not None else get_settings().opportunities_per_document
    if limit <= 0 or not concept_ids:
        return []

    ranked = rank_concepts_by_degree(db, concept_ids)
    if not ranked:
        return []

    items: list[ContentItem] = []
    used_strategies: set[str] = set()

    # Planning first, generation second. Choosing WHICH angle to teach is deterministic and
    # purely local (strategy_selector runs no LLM), so the whole plan can be decided up front —
    # and once it is, the generation calls are independent of each other and run concurrently.
    # Previously each call waited for the one before it purely because the *selection* was
    # interleaved with it, which made a 5-opportunity document cost five round-trips end to end.
    #
    # Round-robin across concepts rather than exhausting the first one: five angles on the
    # document's five most central ideas teaches more than five angles on its single most central
    # idea. Falls back to revisiting concepts only once every concept has had a turn.
    plan: list[tuple[Concept, object]] = []
    concept_cursor = 0
    while len(plan) < limit:
        if not ranked:
            break
        concept = ranked[concept_cursor % len(ranked)]
        concept_cursor += 1
        # One full pass over every concept without a single eligible strategy means the document
        # has nothing further to offer — stop rather than spin.
        if concept_cursor > len(ranked) * limit:
            break

        selection = select_strategy(db, user_id, concept, exclude=used_strategies)
        if selection is None:
            # Nothing new to say about this concept from an unused angle. Allow a repeat of a
            # strategy used on a *different* concept before giving up on it entirely.
            selection = select_strategy(db, user_id, concept)
            if selection is None:
                continue

        plan.append((concept, selection))
        used_strategies.add(selection.strategy)

    if not plan:
        return []

    responses = await map_bounded(
        plan,
        lambda pair: generate_teaching_response(
            db,
            user_id,
            pair[0].id,
            content_type=OPPORTUNITY_CONTENT_TYPE,
            strategy=pair[1],
        ),
    )

    for (concept, selection), response in zip(plan, responses):
        if isinstance(response, Exception):
            logger.error(
                "opportunity.generation_failed",
                document_id=document_id,
                concept_id=concept.id,
                strategy=selection.strategy,
                error=str(response),
            )
            continue

        strategy = get_strategy(selection.strategy)

        item = ContentItem(
            concept_id=concept.id,
            content_type=OPPORTUNITY_CONTENT_TYPE,
            strategy=response.strategy,
            document_id=document_id,
            payload=json.dumps(
                {"headline": response.headline, "blocks": [block.model_dump() for block in response.blocks]}
            ),
            grounding=response.grounding,
        )
        db.add(item)
        # Commit per item. The original reason was that a held transaction would span the NEXT
        # iteration's multi-second LLM call and keep SQLite's single write lock for minutes —
        # no longer true now that every call finished before this loop starts. It stays because
        # each opportunity is independently useful, so a failure partway through should leave the
        # earlier ones persisted rather than roll the batch back.
        db.commit()
        db.refresh(item)
        items.append(item)

        logger.info(
            "opportunity.generated",
            document_id=document_id,
            concept_id=concept.id,
            node_type=concept.node_type,
            strategy=selection.strategy,
            family=strategy.family if strategy else None,
        )

    logger.info(
        "opportunities.completed",
        document_id=document_id,
        generated=len(items),
        strategies=sorted(used_strategies),
    )
    return items
