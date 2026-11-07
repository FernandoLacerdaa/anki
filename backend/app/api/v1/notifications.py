import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.accounts import limits
from app.accounts.deps import get_current_user
from app.accounts.ownership import owned_notification, owned_space
from app.core.latex_render import render_latex, render_prose
from app.core.queue.base import TaskQueue
from app.db.models import ContentItem, NotificationQueueItem, User
from app.dependencies import get_db, get_task_queue
from app.pipeline.notification.engine import serve_next_notification
from app.pipeline.notification.interactions import INTERACTION_TO_RESPONSE_TYPE, handle_interaction
from app.pipeline.notification.skip import skip_notification
from app.schemas.notification import InteractionRequest, InteractionResponse, NotificationResponse, SkipResponse

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _render_blocks(blocks: list[dict]) -> list[dict]:
    """Render math to Unicode for display (CORRECT.md Task 2). Notation reaches the client from
    three directions: the dedicated `latex` field, *delimited* inline math in prose, and —
    the leak the first pass missed — **undelimited** LaTeX the model drops bare into a sentence
    (`\\sigma^2`), plus markdown artifacts (**bold**, backticks) the watch can't render.
    `render_prose` handles all of the prose cases; `render_latex` the formula field. Done at the
    presentation boundary (the stored payload keeps raw LaTeX as the source of truth) and
    memoized, so it adds no meaningful latency."""
    rendered = []
    for block in blocks:
        latex = block.get("latex")
        rendered.append(
            {
                **block,
                "content": render_prose(block.get("content", "")),
                "latex": render_latex(latex) if latex else None,
            }
        )
    return rendered


def _to_response(db: Session, notification: NotificationQueueItem) -> NotificationResponse:
    content_item = db.get(ContentItem, notification.content_item_id)
    payload = json.loads(content_item.payload)
    return NotificationResponse(
        id=notification.id,
        status=notification.status,
        concept_id=content_item.concept_id,
        content_type=content_item.content_type,
        headline=render_prose(payload.get("headline", "")),
        blocks=_render_blocks(payload.get("blocks", [])),
        grounding=content_item.grounding,
        strategy=content_item.strategy,
        reason=json.loads(notification.reason) if notification.reason else {},
        created_at=notification.created_at,
    )


@router.post("/generate", response_model=NotificationResponse, status_code=201)
async def generate(
    study_space_id: str = Query(..., description="The Study Space to teach from. Required — teaching is never cross-subject."),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    task_queue: TaskQueue = Depends(get_task_queue),
) -> NotificationResponse:
    """"Teach me next." Precompute-first (IMPROVEMENTS.md): serves a pre-generated teaching
    opportunity from the pool without a synchronous LLM call in the common case, falling back to
    live generation only when the pool is empty — and scheduling a background top-up so that
    fallback doesn't become permanent.

    `study_space_id` is required (NEW_STRUCTURE.MD §15): this endpoint used to accept no space and
    pick across every subject the student had uploaded. `/study-spaces/{id}/next` is the route the
    watch actually uses; this one remains for direct API use."""
    owned_space(db, study_space_id, user)
    limits.charge(db, user, limits.LESSONS)
    notification = await serve_next_notification(db, user.id, study_space_id=study_space_id, task_queue=task_queue)
    if notification is None:
        raise HTTPException(status_code=404, detail="No eligible candidate right now")
    return _to_response(db, notification)


@router.get("/queued", response_model=list[NotificationResponse])
async def list_queued(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[NotificationResponse]:
    notifications = (
        db.query(NotificationQueueItem)
        .filter(NotificationQueueItem.user_id == user.id, NotificationQueueItem.status == "queued")
        .all()
    )
    return [_to_response(db, n) for n in notifications]


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> NotificationResponse:
    return _to_response(db, owned_notification(db, notification_id, user))


@router.post("/{notification_id}/skip", response_model=SkipResponse)
async def skip(
    notification_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SkipResponse:
    """"Not this — teach me the same material a different way" (OPUS Task 4).

    Distinct from `dismiss`: skipping is a request for another angle, not an exit. The next
    explanation is guaranteed to come from a different teaching strategy (and, where one is
    available, a different *family* of strategy), served from the document's pre-generated pool
    when possible and generated on demand when not.
    """
    previous = owned_notification(db, notification_id, user)
    limits.charge(db, user, limits.LESSONS)
    previous_item = db.get(ContentItem, previous.content_item_id)
    previous_strategy = previous_item.strategy if previous_item else None

    try:
        follow_up = await skip_notification(db, user.id, notification_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if follow_up is None:
        # Every angle this material supports has already been shown. Saying so is the honest
        # answer; regenerating a near-duplicate to avoid an empty response would defeat Skip.
        return SkipResponse(
            notification_id=notification_id,
            status="skipped",
            exhausted=True,
            previous_strategy=previous_strategy,
        )

    next_item = db.get(ContentItem, follow_up.content_item_id)
    return SkipResponse(
        notification_id=notification_id,
        status="skipped",
        next_notification_id=follow_up.id,
        next_strategy=next_item.strategy if next_item else None,
        previous_strategy=previous_strategy,
    )


@router.post("/{notification_id}/interact", response_model=InteractionResponse)
async def interact(
    notification_id: str,
    request: InteractionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InteractionResponse:
    """The continuous learning loop's feedback half (FINAL_STEP Part 5): each interaction
    (teach_me_more / show_another_analogy) feeds back into the Student Model (Part 4) and returns a
    follow-up taught from a different angle. The vocabulary has been pared to just these two:
    grading chips ("Too easy"/"Too difficult") were removed so grading happens only through the
    review contract, and "Dismiss"/"Not relevant" were removed because leaving is the watch's
    native swipe-back gesture, not a button."""
    if request.interaction_type not in INTERACTION_TO_RESPONSE_TYPE:
        raise HTTPException(status_code=400, detail=f"Unknown interaction_type: {request.interaction_type}")

    owned_notification(db, notification_id, user)
    limits.charge(db, user, limits.LESSONS)
    try:
        return await handle_interaction(db, user.id, notification_id, request.interaction_type)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
