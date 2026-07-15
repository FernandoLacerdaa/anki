from datetime import datetime

from pydantic import BaseModel


class TeachingBlockResponse(BaseModel):
    block_type: str
    content: str
    # Display notation for mathematical blocks, as LaTeX. None for prose blocks. Clients that
    # cannot typeset it can still show it verbatim — that is strictly better than the pre-OPUS
    # behaviour, where the notation never left the backend at all.
    latex: str | None = None


class NotificationResponse(BaseModel):
    id: str
    status: str
    concept_id: str
    content_type: str
    headline: str
    blocks: list[TeachingBlockResponse]
    grounding: str
    # The teaching strategy behind this explanation (intuition, derivation, hidden_assumption, …).
    # Surfaced so the client can tell the student *how* they are being taught, and so Skip's
    # promise of a different angle is visible rather than asserted.
    strategy: str | None = None
    reason: dict
    created_at: datetime


class InteractionRequest(BaseModel):
    interaction_type: str  # dismiss | save_for_later | teach_me_more | show_another_analogy | too_easy | too_difficult | not_relevant


class InteractionResponse(BaseModel):
    notification_id: str
    status: str
    follow_up_notification_id: str | None = None


class SkipResponse(BaseModel):
    """Skip always reports what it did. `exhausted` is a real, honest outcome — the material has
    no further unseen angle — and is distinct from an error."""

    notification_id: str
    status: str
    next_notification_id: str | None = None
    next_strategy: str | None = None
    previous_strategy: str | None = None
    exhausted: bool = False
