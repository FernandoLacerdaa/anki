import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.db.models import ContentItem, NotificationQueueItem
from app.dependencies import get_db
from app.pipeline.notification.engine import generate_notification
from app.pipeline.notification.interactions import INTERACTION_TO_RESPONSE_TYPE, handle_interaction
from app.pipeline.notification.skip import skip_notification
from app.schemas.notification import InteractionRequest, InteractionResponse, NotificationResponse, SkipResponse

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _to_response(db: Session, notification: NotificationQueueItem) -> NotificationResponse:
    content_item = db.get(ContentItem, notification.content_item_id)
    payload = json.loads(content_item.payload)
    return NotificationResponse(
        id=notification.id,
        status=notification.status,
        concept_id=content_item.concept_id,
        content_type=content_item.content_type,
        headline=payload.get("headline", ""),
        blocks=payload.get("blocks", []),
        grounding=content_item.grounding,
        strategy=content_item.strategy,
        reason=json.loads(notification.reason) if notification.reason else {},
        created_at=notification.created_at,
    )


@router.post("/generate", response_model=NotificationResponse, status_code=201)
async def generate(db: Session = Depends(get_db)) -> NotificationResponse:
    """The continuous learning loop's generation half (FINAL_STEP Part 5): orchestrator decides,
    Teacher Agent generates, result is queued with a structured explanation (Part 4)."""
    user = get_or_create_default_user(db)
    notification = await generate_notification(db, user.id)
    if notification is None:
        raise HTTPException(status_code=404, detail="No eligible candidate right now")
    return _to_response(db, notification)


@router.get("/queued", response_model=list[NotificationResponse])
async def list_queued(db: Session = Depends(get_db)) -> list[NotificationResponse]:
    user = get_or_create_default_user(db)
    notifications = (
        db.query(NotificationQueueItem)
        .filter(NotificationQueueItem.user_id == user.id, NotificationQueueItem.status == "queued")
        .all()
    )
    return [_to_response(db, n) for n in notifications]


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(notification_id: str, db: Session = Depends(get_db)) -> NotificationResponse:
    notification = db.get(NotificationQueueItem, notification_id)
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return _to_response(db, notification)


@router.post("/{notification_id}/skip", response_model=SkipResponse)
async def skip(notification_id: str, db: Session = Depends(get_db)) -> SkipResponse:
    """"Not this — teach me the same material a different way" (OPUS Task 4).

    Distinct from `dismiss`: skipping is a request for another angle, not an exit. The next
    explanation is guaranteed to come from a different teaching strategy (and, where one is
    available, a different *family* of strategy), served from the document's pre-generated pool
    when possible and generated on demand when not.
    """
    user = get_or_create_default_user(db)
    previous = db.get(NotificationQueueItem, notification_id)
    if previous is None:
        raise HTTPException(status_code=404, detail="Notification not found")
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
async def interact(notification_id: str, request: InteractionRequest, db: Session = Depends(get_db)) -> InteractionResponse:
    """The continuous learning loop's feedback half (FINAL_STEP Part 5): every interaction type
    (dismiss/save_for_later/teach_me_more/show_another_analogy/too_easy/too_difficult/
    not_relevant) feeds back into the Student Model (Part 4)."""
    if request.interaction_type not in INTERACTION_TO_RESPONSE_TYPE:
        raise HTTPException(status_code=400, detail=f"Unknown interaction_type: {request.interaction_type}")

    user = get_or_create_default_user(db)
    try:
        return await handle_interaction(db, user.id, notification_id, request.interaction_type)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
