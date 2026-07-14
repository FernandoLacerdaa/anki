from datetime import datetime

from pydantic import BaseModel


class InsightResponse(BaseModel):
    id: str
    concept_id: str
    concept_name: str
    title: str
    body: str
    grounding: str
    created_at: datetime
