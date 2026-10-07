"""Keep a Study Space to a size a person can actually learn.

Extraction is thorough by design: it reads every chunk and returns every concept it can justify.
For a lecture that is exactly right — eight concepts, all of them worth teaching. For a 500-page
book it produced 304, and that is not a curriculum, it is an index. A student working through one
concept at a time on a watch will never reach concept 280, the dashboard drawing all of them is
unreadable, and every downstream stage (expansion, teaching opportunities) spends effort spread
across nodes that matter very little.

So after extraction, a space keeps its most *central* concepts — the ones the document relates the
most other ideas to — up to a budget, and the rest are discarded. Centrality is the same
deterministic ranking the Teacher Agent already uses to decide what a document is "about"
(`rank_concepts_by_degree`), so there is one notion of importance in the system, not two.

Discarding rather than hiding is deliberate and safe *at this point in ingestion*: the only rows
that reference a freshly extracted concept are its edges. Reviews, misconceptions, lessons and
expansions are all created later, from the kept set. Hiding them behind a status flag would instead
require every query in the system to remember to filter them out — the orchestrator's candidate
generation, for one, does not filter by status — which is exactly the kind of invariant that
silently breaks.
"""

import structlog
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.models import Concept, ConceptEdge
from app.pipeline.generation.teacher_agent import rank_concepts_by_degree

logger = structlog.get_logger()


def apply_concept_budget(db: Session, study_space_id: str, concept_ids: list[str], budget: int) -> list[str]:
    """Keep at most `budget` of `concept_ids`, the most central first; delete the rest.

    Returns the kept ids in their ORIGINAL first-seen order, not in rank order — downstream stages
    break ties on document position, and reordering here would quietly change which concept the
    first lesson is about.

    `budget <= 0` disables the budget entirely.
    """
    if budget <= 0 or len(concept_ids) <= budget:
        return concept_ids

    ranked = rank_concepts_by_degree(db, concept_ids)
    keep = {concept.id for concept in ranked[:budget]}
    # Defensive scoping: only ever delete concepts that belong to the space being built. A concept
    # id from anywhere else reaching this function would be a bug, and the cost of that bug must
    # not be another subject's data.
    drop = [
        concept.id
        for concept in ranked[budget:]
        if concept.document_id == study_space_id
    ]

    if drop:
        db.query(ConceptEdge).filter(
            or_(ConceptEdge.from_concept_id.in_(drop), ConceptEdge.to_concept_id.in_(drop))
        ).delete(synchronize_session=False)
        db.query(Concept).filter(Concept.id.in_(drop), Concept.document_id == study_space_id).delete(
            synchronize_session=False
        )

    logger.info(
        "concept_budget.applied",
        study_space_id=study_space_id,
        extracted=len(concept_ids),
        kept=len(keep),
        discarded=len(drop),
    )
    return [concept_id for concept_id in concept_ids if concept_id in keep]
