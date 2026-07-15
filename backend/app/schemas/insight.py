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


class OpportunityBlockResponse(BaseModel):
    block_type: str
    content: str
    latex: str | None = None


class OpportunityResponse(BaseModel):
    """One of the many teaching opportunities a document yields (OPUS Task 3).

    Distinct from InsightResponse, which is Step 3's single {title, body} insight and keeps its
    shape: an opportunity is a multi-block explanation carrying the strategy that produced it and
    the notation it teaches, and it is the pool Skip draws from.
    """

    id: str
    concept_id: str
    concept_name: str
    node_type: str
    strategy: str | None
    family: str | None
    headline: str
    blocks: list[OpportunityBlockResponse]
    grounding: str
    served: bool
    created_at: datetime
