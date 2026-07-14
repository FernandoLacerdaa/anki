from datetime import datetime

from pydantic import BaseModel


class ConnectionOpportunityResponse(BaseModel):
    id: str
    concept_a_id: str
    concept_a_name: str
    concept_b_id: str
    concept_b_name: str
    connection_type: str
    evidence: str
    confidence: float
    educational_value: float
    transfer_potential: float
    estimated_learning_gain: float
    suggested_teaching_angle: str
    difficulty: str
    status: str
    score_breakdown: dict
    created_at: datetime


class DiscoveryRunResponse(BaseModel):
    opportunities: list[ConnectionOpportunityResponse]
    metrics: dict[str, int]
