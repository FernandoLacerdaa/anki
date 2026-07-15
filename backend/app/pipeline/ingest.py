import asyncio
from datetime import datetime, timezone

import structlog

from app.core.embeddings.factory import get_embedding_client
from app.core.observability import timed_stage
from app.core.storage.factory import get_storage_client
from app.db.base import SessionLocal
from app.db.models import Document, DocumentChunk
from app.pipeline.chunking import chunk_pages
from app.pipeline.cleaning import clean_pages
from app.pipeline.extraction.dedup import ConceptResolver
from app.pipeline.generation.opportunities import generate_document_opportunities
from app.pipeline.generation.teacher_agent import generate_and_persist_insight
from app.pipeline.graph_insertion import process_chunk
from app.pipeline.parsing.factory import parse_document

logger = structlog.get_logger()


def process_document(document_id: str) -> None:
    """Entrypoint enqueued by the upload endpoint via TaskQueue. Owns its own DB session since
    it runs on a worker thread, separate from the request that triggered it."""
    asyncio.run(_process_document_async(document_id))


async def _process_document_async(document_id: str) -> None:
    db = SessionLocal()
    log = logger.bind(document_id=document_id)
    try:
        document = db.get(Document, document_id)
        if document is None:
            log.error("ingest.document_not_found")
            return

        document.status = "processing"
        db.commit()

        with timed_stage("fetch_and_parse", document_id=document_id):
            file_bytes = get_storage_client().get(document.storage_key)
            pages = parse_document(file_bytes, document.content_type or "application/pdf")

        with timed_stage("clean", document_id=document_id):
            cleaned_pages = clean_pages(pages)

        with timed_stage("chunk", document_id=document_id) as log_chunk:
            chunks = chunk_pages(cleaned_pages)
            for chunk in chunks:
                db.add(
                    DocumentChunk(
                        document_id=document.id,
                        page_number=chunk.page_number,
                        chunk_index=chunk.chunk_index,
                        text=chunk.text,
                    )
                )
            db.commit()
            log_chunk.info("chunk.count", count=len(chunks))

        # First-seen order preserved (not a set): teacher_agent's tie-break needs a stable,
        # portable ordering signal, since created_at alone has only second-resolution on SQLite
        # and can't reliably break ties between concepts created in the same batch.
        touched_concept_ids: dict[str, None] = {}
        with timed_stage("extract_and_insert_graph", document_id=document_id) as log_extract:
            resolver = ConceptResolver(db, document.user_id, get_embedding_client())
            for chunk in chunks:
                if not chunk.text.strip():
                    continue
                concept_ids = await process_chunk(db, resolver, document.id, chunk.text)
                touched_concept_ids.update(dict.fromkeys(concept_ids))
            db.commit()
            log_extract.info("extraction.concepts_touched", count=len(touched_concept_ids))

        with timed_stage("teach", document_id=document_id):
            await generate_and_persist_insight(db, list(touched_concept_ids))
            db.commit()

        # A document is a collection of teaching opportunities, not one insight (OPUS Task 3).
        # Deliberately after the document is otherwise complete and separately guarded: this is
        # the most expensive stage (one LLM call per opportunity), and a failure here must not
        # discard the knowledge graph we just successfully built — the concepts, edges and the
        # Step 3 insight are all still valid and useful without the pre-generated pool.
        with timed_stage("opportunities", document_id=document_id) as log_opportunities:
            try:
                opportunities = await generate_document_opportunities(
                    db, document.user_id, document.id, list(touched_concept_ids)
                )
                db.commit()
                log_opportunities.info("opportunities.count", count=len(opportunities))
            except Exception as exc:  # noqa: BLE001 - non-fatal enrichment, never fails the ingest
                db.rollback()
                log_opportunities.error("opportunities.failed", error=str(exc))

        document.status = "processed"
        document.processed_at = datetime.now(timezone.utc)
        db.commit()
        log.info("ingest.completed")

    except Exception as exc:  # noqa: BLE001 - top-level pipeline guard, always records the failure
        db.rollback()
        document = db.get(Document, document_id)
        if document is not None:
            document.status = "error"
            document.error_message = str(exc)
            db.commit()
        log.error("ingest.failed", error=str(exc))
        raise
    finally:
        db.close()
