from datetime import datetime

from pydantic import BaseModel


class ReviewRequest(BaseModel):
    concept_id: str
    content_item_id: str
    response_type: str  # knew_it | didnt_know | interesting | explain_more
    response_time_ms: int | None = None


class ReviewStateResponse(BaseModel):
    concept_id: str
    knowledge_state: str
    misconceived: bool
    mastery: float
    stability: float
    difficulty: float
    retrievability: float
    reps: int
    lapses: int
    mental_model_maturity: float
    transfer_ability: float
    confidence: float
    curiosity: float
    concept_confusion: float
    misconception_pressure: int
    explanation_attempts: int
    due_at: datetime | None
    last_reviewed_at: datetime | None
    updated_at: datetime

    model_config = {"from_attributes": True}
