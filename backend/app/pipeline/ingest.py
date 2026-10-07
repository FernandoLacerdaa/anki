import asyncio
from datetime import datetime, timezone

import structlog

from app.config import get_settings
from app.core.concurrency import map_bounded
from app.core.embeddings.factory import get_embedding_client
from app.core.observability import timed_stage
from app.core.storage.factory import get_storage_client
from app.db.base import SessionLocal
from app.db.models import Document, DocumentChunk
from app.pipeline.chunking import chunk_pages
from app.pipeline.cleaning import clean_pages
from app.pipeline.concept_budget import apply_concept_budget
from app.pipeline.extraction.concept_extractor import extract_from_chunk
from app.pipeline.extraction.dedup import ConceptResolver
from app.pipeline.generation.opportunities import generate_document_opportunities
from app.pipeline.generation.teacher_agent import generate_and_persist_insight
from app.pipeline.graph_insertion import insert_extraction
from app.pipeline.knowledge_expansion.engine import run_knowledge_expansion
from app.pipeline.study_space.metadata import generate_and_store_metadata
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
            # Scope dedup to THIS study space (IMPROVEMENTS.md): concepts merge across chunks of
            # the same document, never across documents — each Study Space is its own graph.
            resolver = ConceptResolver(db, document.user_id, get_embedding_client(), study_space_id=document.id)
            populated = [chunk for chunk in chunks if chunk.text.strip()]

            # Extract every chunk concurrently — the calls are independent, and awaiting them one
            # at a time made a document cost the sum of every chunk's latency instead of the
            # slowest one. Insertion below stays strictly sequential and in chunk order, because
            # dedup's merge target depends on resolution order (see insert_extraction).
            extractions = await map_bounded(populated, lambda chunk: extract_from_chunk(chunk.text))

            usable = []
            for chunk, extraction in zip(populated, extractions):
                if isinstance(extraction, Exception):
                    log.error("extraction.chunk_failed", page=chunk.page_number, error=str(extraction))
                    continue
                usable.append(extraction)

            # Embed EVERY chunk's candidates in one call, before the first write. Doing it per
            # chunk still put chunk 2's network round-trip after chunk 1's flush — i.e. inside
            # the open write transaction — which is what held SQLite's single write lock long
            # enough to fail a concurrent upload with "database is locked".
            flat_candidates = [candidate for extraction in usable for candidate in extraction.concepts]
            flat_embeddings = resolver.embed_candidates(flat_candidates)

            cursor = 0
            for extraction in usable:
                count = len(extraction.concepts)
                concept_ids = insert_extraction(
                    db, resolver, document.id, extraction, embeddings=flat_embeddings[cursor : cursor + count]
                )
                cursor += count
                touched_concept_ids.update(dict.fromkeys(concept_ids))
            db.commit()
            log_extract.info("extraction.concepts_touched", count=len(touched_concept_ids))

        # Concept budget (see pipeline/concept_budget.py). It runs HERE, before metadata, the first
        # lesson, opportunities and expansion, for two reasons: at this point nothing but edges
        # refers to the new concepts, so discarding the peripheral ones leaves nothing dangling;
        # and every later stage then works from the central set — the AI title is built from the
        # concepts that matter, and no lesson is ever generated for one that is about to go.
        with timed_stage("concept_budget", document_id=document_id) as log_budget:
            kept = apply_concept_budget(
                db, document.id, list(touched_concept_ids), get_settings().max_concepts_per_space
            )
            touched_concept_ids = dict.fromkeys(kept)
            db.commit()
            log_budget.info("concept_budget.kept", count=len(kept))

        # Study Space metadata (IMPROVEMENTS.md): one LLM call, stored permanently, so the library
        # can render this space's card (title/subject/difficulty) with zero further AI work. Runs
        # right after the graph exists so the title reflects the actual concepts. Non-fatal: a
        # space with no metadata still teaches fine, it just shows its filename until backfilled.
        with timed_stage("study_space_metadata", document_id=document_id) as log_meta:
            try:
                await generate_and_store_metadata(db, document.id)
                db.commit()
                log_meta.info("metadata.generated", title=document.title)
            except Exception as exc:  # noqa: BLE001 - non-fatal enrichment, never fails the ingest
                db.rollback()
                # Even if the LLM metadata failed, record the concept count — it's free and the
                # library card needs it.
                document.concept_count = len(touched_concept_ids)
                db.commit()
                log_meta.error("metadata.failed", error=str(exc))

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

        # Knowledge Expansion (FEATURES.md): immediately enrich this Study Space's most central
        # concepts with surrounding knowledge a great professor would add beyond the notes, so the
        # very first thing taught about a concept can already go deeper than the source. Scoped to
        # THIS space (NEW_STRUCTURE.MD): it previously selected from every concept the user owned,
        # so uploading Probability could spend its expansion budget deepening Linear Algebra. Same
        # non-fatal guard as opportunities — expertise enrichment must never fail the ingest.
        with timed_stage("knowledge_expansion", document_id=document_id) as log_expansion:
            try:
                expansions, _metrics = await run_knowledge_expansion(db, document.user_id, document.id)
                db.commit()
                log_expansion.info("expansion.count", count=len(expansions))
            except Exception as exc:  # noqa: BLE001 - non-fatal enrichment, never fails the ingest
                db.rollback()
                log_expansion.error("expansion.failed", error=str(exc))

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
