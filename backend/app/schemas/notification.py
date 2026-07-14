from datetime import datetime

from pydantic import BaseModel


class TeachingBlockResponse(BaseModel):
    block_type: str
    content: str


class NotificationResponse(BaseModel):
    id: str
    status: str
    concept_id: str
    content_type: str
    headline: str
    blocks: list[TeachingBlockResponse]
    grounding: str
    reason: dict
    created_at: datetime


class InteractionRequest(BaseModel):
    interaction_type: str  # dismiss | save_for_later | teach_me_more | show_another_analogy | too_easy | too_difficult | not_relevant


class InteractionResponse(BaseModel):
    notification_id: str
    status: str
    follow_up_notification_id: str | None = None
