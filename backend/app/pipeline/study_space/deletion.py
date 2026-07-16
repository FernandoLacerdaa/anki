"""Safe, atomic Study Space deletion (IMPROVEMENTS.md).

Deletion is split into two halves for responsiveness:

1. **Mark** (synchronous, instant): the request handler sets `status="deleting"` and stamps
   `deleted_at`. The space vanishes from the library immediately — the UI never waits for cleanup.
2. **Purge** (asynchronous): a background task removes the storage object, chunks, concepts, edges,
   teaching opportunities, expansions, student-model rows, and notifications belonging to the
   space, then deletes the space row itself. It runs in one transaction and rolls back on failure,
   so a crash mid-cleanup leaves the space marked-deleted-and-retryable rather than half-gone.

Because dedup is now scoped per Study Space (a concept belongs to exactly one space), "preserve
genuinely shared objects" is automatic: a space owns its concepts outright, so purging them can
never orphan another space. The only genuinely shared row is the `User`, which is never touched.
"""

import structlog
from sqlalchemy.orm import Session

from app.core.storage.factory import get_storage_client
from app.db.base import SessionLocal
from app.db.models import (
    Concept,
    ConceptEdge,
    ConnectionOpportunity,
    ContentItem,
    Document,
    DocumentChunk,
    ExpansionOpportunity,
    Misconception,
    NotificationQueueItem,
    ReviewLog,
    ReviewState,
)

logger = structlog.get_logger()


def mark_deleted(db: Session, document: Document) -> None:
    """Synchronous, instant: hide the space from the library. Caller commits."""
    from datetime import datetime, timezone

    document.status = "deleting"
    document.deleted_at = datetime.now(timezone.utc)


def purge_study_space(document_id: str) -> None:
    """Background cleanup entrypoint (enqueued after mark_deleted). Owns its own DB session since
    it runs on a worker thread. Atomic: all-or-nothing, so a failure is safely retryable."""
    db = SessionLocal()
    log = logger.bind(document_id=document_id)
    try:
        document = db.get(Document, document_id)
        if document is None:
            log.info("study_space.purge_skipped_already_gone")
            return

        concept_ids = [
            concept_id for (concept_id,) in db.query(Concept.id).filter(Concept.document_id == document_id).all()
        ]

        # Remove the stored file first (idempotent — a missing object is fine, the row is what
        # matters). Storage failures must not block the DB cleanup, so they're logged, not raised.
        try:
            get_storage_client().delete(document.storage_key)
        except Exception as exc:  # noqa: BLE001 - object may already be gone; DB cleanup still proceeds
            log.warning("study_space.storage_delete_failed", error=str(exc))

        if concept_ids:
            content_item_ids = [
                content_item_id
                for (content_item_id,) in db.query(ContentItem.id).filter(ContentItem.concept_id.in_(concept_ids)).all()
            ]
            if content_item_ids:
                db.query(NotificationQueueItem).filter(
                    NotificationQueueItem.content_item_id.in_(content_item_ids)
                ).delete(synchronize_session=False)
            db.query(ContentItem).filter(ContentItem.concept_id.in_(concept_ids)).delete(synchronize_session=False)
            db.query(ExpansionOpportunity).filter(ExpansionOpportunity.concept_id.in_(concept_ids)).delete(
                synchronize_session=False
            )
            db.query(ConnectionOpportunity).filter(
                (ConnectionOpportunity.concept_a_id.in_(concept_ids))
                | (ConnectionOpportunity.concept_b_id.in_(concept_ids))
            ).delete(synchronize_session=False)
            db.query(ConceptEdge).filter(
                (ConceptEdge.from_concept_id.in_(concept_ids)) | (ConceptEdge.to_concept_id.in_(concept_ids))
            ).delete(synchronize_session=False)
            db.query(ReviewState).filter(ReviewState.concept_id.in_(concept_ids)).delete(synchronize_session=False)
            db.query(ReviewLog).filter(ReviewLog.concept_id.in_(concept_ids)).delete(synchronize_session=False)
            db.query(Misconception).filter(Misconception.concept_id.in_(concept_ids)).delete(synchronize_session=False)
            db.query(Concept).filter(Concept.id.in_(concept_ids)).delete(synchronize_session=False)

        db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).delete(synchronize_session=False)
        db.query(Document).filter(Document.id == document_id).delete(synchronize_session=False)

        db.commit()
        log.info("study_space.purged", concepts_removed=len(concept_ids))
    except Exception as exc:  # noqa: BLE001 - roll back so the half-done delete is retryable
        db.rollback()
        log.error("study_space.purge_failed", error=str(exc))
        raise
    finally:
        db.close()
