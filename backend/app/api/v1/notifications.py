import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.db.models import ContentItem, NotificationQueueItem
from app.dependencies import get_db
from app.pipeline.notification.engine import generate_notification
from app.pipeline.notification.interactions import INTERACTION_TO_RESPONSE_TYPE, handle_interaction
from app.schemas.notification import InteractionRequest, InteractionResponse, NotificationResponse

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
