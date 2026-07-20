import json
import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.core.queue.base import TaskQueue
from app.db.models import Concept, Document, ReviewState
from app.dependencies import get_db, get_task_queue
from app.pipeline.notification.engine import serve_next_notification
from app.pipeline.study_space.deletion import mark_deleted, purge_study_space
from app.schemas.notification import NotificationResponse
from app.schemas.study_space import DeleteAccepted, StudySpaceCard, StudySpaceDetail

router = APIRouter(prefix="/study-spaces", tags=["study-spaces"])


def _display_title(document: Document) -> str:
    """The AI title when we have one, otherwise a cleaned-up filename — never a raw
    "lecture7_final.pdf". Falls back gracefully so a space whose metadata generation failed still
    shows something readable."""
    if document.title:
        return document.title
    stem = os.path.splitext(document.filename or "Untitled")[0]
    return stem.replace("_", " ").replace("-", " ").strip().title() or "Untitled"


def _progress_by_space(db: Session, user_id: str) -> dict[str, float]:
    """Mean mastery per study space, for every space, in ONE grouped aggregate.

    Concepts the student has never touched have no ReviewState row and correctly count as 0 via the
    outer join — "how much of this space have I learned", not "how well am I doing on the bits I've
    seen". Deliberately not a per-card query: the library's whole promise is that it opens
    instantly, and N cards must never mean N round trips."""
    rows = (
        db.query(Concept.document_id, func.coalesce(func.sum(ReviewState.mastery), 0.0))
        .outerjoin(ReviewState, and_(ReviewState.concept_id == Concept.id, ReviewState.user_id == user_id))
        .filter(Concept.user_id == user_id, Concept.status == "active", Concept.document_id.isnot(None))
        .group_by(Concept.document_id)
        .all()
    )
    return {document_id: float(total or 0.0) for document_id, total in rows}


def _card(document: Document, mastery_total: float) -> StudySpaceCard:
    progress = mastery_total / document.concept_count if document.concept_count else 0.0
    return StudySpaceCard(
        id=document.id,
        title=_display_title(document),
        subject=document.subject,
        concept_count=document.concept_count,
        status=document.status,
        last_studied_at=document.last_studied_at,
        progress=min(max(progress, 0.0), 1.0),
    )


@router.get("", response_model=list[StudySpaceCard])
async def list_study_spaces(db: Session = Depends(get_db)) -> list[StudySpaceCard]:
    """The Study Library (IMPROVEMENTS.md) — one lightweight card per space. No graph, no
    concepts, no previews: a single indexed query over the documents table, tiny payload, so the
    watch opens into it instantly. Soft-deleted spaces are excluded."""
    user = get_or_create_default_user(db)
    documents = (
        db.query(Document)
        .filter(Document.user_id == user.id, Document.deleted_at.is_(None))
        # Studied spaces first (is_(None) is False→0 for studied), then most-recently studied, then
        # newest uploads. Avoids NULLS LAST, which older SQLite rejects — portable across backends.
        .order_by(
            Document.last_studied_at.is_(None),
            Document.last_studied_at.desc(),
            Document.uploaded_at.desc(),
            Document.id.desc(),
        )
        .all()
    )
    mastery_by_space = _progress_by_space(db, user.id)
    return [_card(d, mastery_by_space.get(d.id, 0.0)) for d in documents]


@router.get("/{study_space_id}", response_model=StudySpaceDetail)
async def get_study_space(study_space_id: str, db: Session = Depends(get_db)) -> StudySpaceDetail:
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")
    return StudySpaceDetail(
        id=document.id,
        filename=document.filename,
        title=_display_title(document),
        description=document.description,
        subject=document.subject,
        estimated_duration_minutes=document.estimated_duration_minutes,
        dominant_topics=json.loads(document.dominant_topics) if document.dominant_topics else [],
        concept_count=document.concept_count,
        status=document.status,
        uploaded_at=document.uploaded_at,
        last_studied_at=document.last_studied_at,
    )


@router.post("/{study_space_id}/next", response_model=NotificationResponse)
async def next_teaching(
    study_space_id: str,
    db: Session = Depends(get_db),
    task_queue: TaskQueue = Depends(get_task_queue),
) -> NotificationResponse:
    """"Teach me next, inside THIS space." Serves a precomputed teaching opportunity scoped to the
    chosen space — an instant DB read in the common case, no synchronous LLM call (IMPROVEMENTS.md's
    core performance requirement). The orchestrator reasons only over this space's concepts.

    The task queue is passed so serving can top the pool up in the background when it runs low —
    that is what keeps this endpoint instant instead of decaying to a 3s live generation once the
    pre-generated pool is drained."""
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")

    user = get_or_create_default_user(db)
    notification = await serve_next_notification(db, user.id, study_space_id=study_space_id, task_queue=task_queue)
    if notification is None:
        raise HTTPException(status_code=404, detail="Nothing to teach in this space right now")

    # Import here to avoid a circular import at module load (notifications router imports this
    # module's siblings). The serializer is defined once, in the notifications API.
    from app.api.v1.notifications import _to_response

    return _to_response(db, notification)


@router.delete("/{study_space_id}", response_model=DeleteAccepted, status_code=202)
async def delete_study_space(
    study_space_id: str,
    db: Session = Depends(get_db),
    task_queue: TaskQueue = Depends(get_task_queue),
) -> DeleteAccepted:
    """Safe deletion (IMPROVEMENTS.md): mark deleted instantly (the space leaves the library at
    once), then purge storage/chunks/concepts/artifacts asynchronously. Responds 202 immediately —
    the UI never waits for the heavy cleanup."""
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")

    mark_deleted(db, document)
    db.commit()

    task_queue.enqueue(purge_study_space, document.id)
    return DeleteAccepted(id=document.id, status="deleting")
