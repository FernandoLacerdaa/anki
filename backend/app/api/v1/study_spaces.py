import json
from datetime import datetime, timezone
import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.core.time_utils import ensure_aware
from app.core.queue.base import TaskQueue
from app.db.models import Concept, Document, Folder, ReviewState
from app.dependencies import get_db, get_task_queue
from app.pipeline.notification.engine import serve_next_notification
from app.pipeline.orchestrator.orchestrator import OrchestratorDecision, rank_candidates, select_next
from app.pipeline.orchestrator.scoring import ScoreBreakdown
from app.pipeline.student_model.knowledge_state import UNDERSTOOD_PLUS_STATES
from app.pipeline.study_space.deletion import mark_deleted, purge_study_space
from app.schemas.notification import NotificationResponse
from app.schemas.folder import MoveToFolder
from app.schemas.study_space import (
    ConceptRef,
    DeleteAccepted,
    StudySpaceCard,
    StudySpaceDetail,
    StudySpaceProgress,
)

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
        folder_id=document.folder_id,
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
    """This Study Space's home (NEW_STRUCTURE.MD §21): where the student is in THIS subject, and
    what it would teach next. Every number here is derived from this space's own concepts."""
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")

    user = get_or_create_default_user(db)

    # Both aggregates come from one pass over this space's review states — a space overview must
    # not cost a query per concept, and must never touch another space's rows (§19).
    states = (
        db.query(ReviewState)
        .join(Concept, ReviewState.concept_id == Concept.id)
        .filter(
            ReviewState.user_id == user.id,
            Concept.document_id == study_space_id,
            Concept.status == "active",
        )
        .all()
    )
    mastery_total = sum(state.mastery for state in states)
    progress = mastery_total / document.concept_count if document.concept_count else 0.0
    concepts_mastered = sum(1 for state in states if state.knowledge_state in UNDERSTOOD_PLUS_STATES)

    # "Next" is the orchestrator's own answer, not a second heuristic — the overview and the lesson
    # the student gets when they tap must be the same decision.
    decision = select_next(db, user.id, study_space_id)
    next_concept = decision.score.candidate.concept_name if decision is not None else None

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
        progress=min(progress, 1.0),
        concepts_mastered=concepts_mastered,
        next_concept=next_concept,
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


_LIST_LIMIT = 5


@router.get("/{study_space_id}/progress", response_model=StudySpaceProgress)
async def get_progress(study_space_id: str, db: Session = Depends(get_db)) -> StudySpaceProgress:
    """One subject's progress: three counts and three short lists. Scoped to THIS space only.

    Two queries and one orchestrator pass, whatever the size of the space — this backs a screen the
    student opens often, and it must not get slower as their library grows (NEW_STRUCTURE.MD §19).
    """
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")

    user = get_or_create_default_user(db)
    concepts = (
        db.query(Concept)
        .filter(Concept.user_id == user.id, Concept.document_id == study_space_id, Concept.status == "active")
        .all()
    )
    names = {c.id: c.name for c in concepts}
    states = {
        rs.concept_id: rs
        for rs in db.query(ReviewState)
        .filter(ReviewState.user_id == user.id, ReviewState.concept_id.in_(list(names)))
        .all()
    } if names else {}

    mastered, learning, not_started = [], [], []
    for concept_id in names:
        state = states.get(concept_id)
        if state is None or state.knowledge_state == "unknown":
            not_started.append(concept_id)
        elif state.knowledge_state in UNDERSTOOD_PLUS_STATES:
            mastered.append(concept_id)
        else:
            learning.append(concept_id)

    # "Needs review" is the spaced-repetition model's own judgement — the card is due — plus
    # anything already forgotten. Not a heuristic invented for the dashboard.
    now = datetime.now(timezone.utc)
    due = [
        concept_id
        for concept_id, state in states.items()
        if state.knowledge_state == "forgotten"
        or (state.due_at is not None and ensure_aware(state.due_at) <= now and state.knowledge_state != "unknown")
    ]
    due.sort(key=lambda cid: ensure_aware(states[cid].due_at) if states[cid].due_at else now)

    recent = sorted(
        mastered,
        key=lambda cid: ensure_aware(states[cid].last_reviewed_at) if states[cid].last_reviewed_at else now,
        reverse=True,
    )

    # "Up next" is the learning path itself, de-duplicated to one entry per concept (the path can
    # rank the same concept twice, under different content types).
    up_next: list[str] = []
    for breakdown in rank_candidates(db, user.id, study_space_id):
        concept_id = breakdown.candidate.concept_id
        if concept_id not in up_next:
            up_next.append(concept_id)
        if len(up_next) == _LIST_LIMIT:
            break

    total = len(names)
    mastery_sum = sum(state.mastery for state in states.values())

    def refs(ids: list[str]) -> list[ConceptRef]:
        return [ConceptRef(concept_id=cid, name=names[cid]) for cid in ids[:_LIST_LIMIT] if cid in names]

    return StudySpaceProgress(
        study_space_id=document.id,
        title=_display_title(document),
        progress=min(mastery_sum / total, 1.0) if total else 0.0,
        concept_count=total,
        mastered=len(mastered),
        learning=len(learning),
        not_started=len(not_started),
        up_next=refs(up_next),
        needs_review=refs(due),
        recently_mastered=refs(recent),
    )


@router.get("/{study_space_id}/learning-path", response_model=list[ScoreBreakdown])
async def get_learning_path(study_space_id: str, db: Session = Depends(get_db)) -> list[ScoreBreakdown]:
    """This subject's learning path: every eligible next step in THIS Study Space, ranked, each
    with its full per-component score breakdown.

    This replaces the old global `GET /learning/candidates`, which ranked across every concept the
    student owned and so answered "what should I learn next, anywhere?" — a question
    NEW_STRUCTURE.MD says the product should not ask. The path is a property of a subject, not of
    an account: what to learn next in Probability has nothing to do with a Linear Algebra upload.

    Deterministic and LLM-free, like the orchestrator it reads from — this is transparency over the
    decision, not a second decision."""
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")

    user = get_or_create_default_user(db)
    return rank_candidates(db, user.id, study_space_id)


@router.get("/{study_space_id}/next-decision", response_model=OrchestratorDecision)
async def get_next_decision(study_space_id: str, db: Session = Depends(get_db)) -> OrchestratorDecision:
    """What this space would teach next, and why — the winning candidate plus its structured
    explanation, with nothing generated.

    The counterpart to `POST /{id}/next`: that one returns a lesson, this one returns only the
    decision. Replaces the old global `GET /learning/next`. The standalone `/learning/explanation`
    route is gone rather than re-scoped: every breakdown returned by `/learning-path` already
    carries the same components, so it was a third way to read one decision (§26)."""
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")

    user = get_or_create_default_user(db)
    decision = select_next(db, user.id, study_space_id)
    if decision is None:
        raise HTTPException(status_code=404, detail="Nothing to teach in this space right now")
    return decision


@router.put("/{study_space_id}/folder", response_model=StudySpaceCard)
async def move_to_folder(
    study_space_id: str,
    request: MoveToFolder,
    db: Session = Depends(get_db),
) -> StudySpaceCard:
    """Put this Study Space on a shelf, or pass null to unfile it.

    Organizational only. Moving a space between folders changes nothing about its concepts, its
    learning path, its student model or what the Teacher Agent sees — a folder is a label on the
    library view, never a learning scope.
    """
    user = get_or_create_default_user(db)
    document = db.get(Document, study_space_id)
    if document is None or document.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Study space not found")

    if request.folder_id is not None:
        folder = db.get(Folder, request.folder_id)
        if folder is None or folder.user_id != user.id:
            raise HTTPException(status_code=404, detail="Folder not found")

    document.folder_id = request.folder_id
    db.commit()
    db.refresh(document)

    mastery_total = _progress_by_space(db, user.id).get(document.id, 0.0)
    return _card(document, mastery_total)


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
