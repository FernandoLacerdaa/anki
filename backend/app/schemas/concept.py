from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class RelatedConceptEdge(BaseModel):
    concept_id: str
    concept_name: str
    relation_type: str
    direction: Literal["outgoing", "incoming"]


class ConceptResponse(BaseModel):
    id: str
    name: str
    summary: str | None
    status: str
    created_at: datetime
    related: list[RelatedConceptEdge] = []
