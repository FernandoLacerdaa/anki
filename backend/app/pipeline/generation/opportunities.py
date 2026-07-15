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

import json

import structlog
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import ContentItem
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

    # Round-robin across concepts rather than exhausting the first one: five angles on the
    # document's five most central ideas teaches more than five angles on its single most central
    # idea. Falls back to revisiting concepts only once every concept has had a turn.
    concept_cursor = 0
    while len(items) < limit:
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

        strategy = get_strategy(selection.strategy)
        response = await generate_teaching_response(
            db,
            user_id,
            concept.id,
            content_type=OPPORTUNITY_CONTENT_TYPE,
            strategy=selection,
        )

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
        db.flush()
        items.append(item)

        used_strategies.add(selection.strategy)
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
