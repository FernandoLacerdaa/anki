import structlog
from sqlalchemy.orm import Session

from app.db.models import ConceptEdge
from app.pipeline.extraction.concept_extractor import extract_from_chunk
from app.pipeline.extraction.dedup import ConceptResolver

logger = structlog.get_logger()


async def process_chunk(db: Session, resolver: ConceptResolver, document_id: str, chunk_text: str) -> list[str]:
    """Extracts concepts+edges from one chunk, resolves/merges concepts, and inserts edges.

    Kept as the one-chunk-at-a-time path (used by callers with a single chunk, and by tests).
    Ingestion instead extracts every chunk concurrently and then calls `insert_extraction` in
    chunk order — see `insert_extraction` for why the two halves are split.
    """
    result = await extract_from_chunk(chunk_text)
    return insert_extraction(db, resolver, document_id, result)


def insert_extraction(
    db: Session,
    resolver: ConceptResolver,
    document_id: str,
    result,
    embeddings: list[list[float]] | None = None,
) -> list[str]:
    """Resolves/merges one chunk's extracted concepts and inserts its edges.

    Deliberately synchronous and deliberately separate from the LLM call above. The extraction
    calls are independent and can run concurrently, but this half cannot: `resolver` carries the
    merge pool, so whichever chunk resolves first becomes the merge *target* for every later
    near-duplicate. Running these interleaved would make the resulting graph depend on network
    timing. Ingestion therefore parallelises extraction and then applies the results strictly in
    chunk order, which is what the sequential version did.

    Quality verification (Step2 §3 stage 10): edges referencing an unresolved title or forming
    a self-loop after merge resolution are dropped, not persisted as malformed graph data.
    Returns the resolved concept ids touched by this chunk (post-dedup), for the Teacher Agent's
    concept selection — a merged concept's id appears here even if it wasn't newly created.
    """
    # Embeddings must already exist (ingestion computes the whole document's in one call) or be
    # fetched here for a lone chunk. Either way they are resolved before the first write:
    # a round-trip inside the open write transaction is what held SQLite's lock — see resolve_many.
    resolved = resolver.resolve_many(list(result.concepts), document_id, embeddings=embeddings)
    title_to_concept = {
        candidate.title: concept for candidate, (concept, _merged) in zip(result.concepts, resolved)
    }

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
