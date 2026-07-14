import structlog
from sqlalchemy.orm import Session

from app.db.models import ConceptEdge
from app.pipeline.extraction.concept_extractor import extract_from_chunk
from app.pipeline.extraction.dedup import ConceptResolver

logger = structlog.get_logger()


async def process_chunk(db: Session, resolver: ConceptResolver, document_id: str, chunk_text: str) -> list[str]:
    """Extracts concepts+edges from one chunk, resolves/merges concepts, and inserts edges.
    Quality verification (Step2 §3 stage 10): edges referencing an unresolved title or forming
    a self-loop after merge resolution are dropped, not persisted as malformed graph data.
    Returns the resolved concept ids touched by this chunk (post-dedup), for the Teacher Agent's
    concept selection — a merged concept's id appears here even if it wasn't newly created."""
    result = await extract_from_chunk(chunk_text)

    title_to_concept = {}
    for candidate in result.concepts:
        concept, _merged = resolver.resolve(candidate, document_id)
        title_to_concept[candidate.title] = concept

    edges_inserted = 0
    for edge in result.edges:
        from_concept = title_to_concept.get(edge.from_title)
        to_concept = title_to_concept.get(edge.to_title)
        if from_concept is None or to_concept is None:
            logger.warning("edge.dropped_unknown_reference", from_title=edge.from_title, to_title=edge.to_title)
            continue
        if from_concept.id == to_concept.id:
            logger.warning("edge.dropped_self_loop", concept_id=from_concept.id)
            continue
        db.add(
            ConceptEdge(
                from_concept_id=from_concept.id,
                to_concept_id=to_concept.id,
                relation_type=edge.relation_type,
            )
        )
        edges_inserted += 1

    logger.info(
        "chunk.processed",
        document_id=document_id,
        concepts_extracted=len(result.concepts),
        edges_inserted=edges_inserted,
    )
    return [concept.id for concept in title_to_concept.values()]
