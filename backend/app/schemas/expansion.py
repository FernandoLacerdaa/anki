from datetime import datetime

from pydantic import BaseModel


class ExpansionOpportunityResponse(BaseModel):
    id: str
    concept_id: str
    concept_name: str
    expansion_type: str
    title: str
    insight: str
    teaching_angle: str
    educational_value: float
    difficulty: str
    status: str
    taught: bool
    created_at: datetime


class ExpansionRunResponse(BaseModel):
    opportunities: list[ExpansionOpportunityResponse]
    metrics: dict[str, int]
