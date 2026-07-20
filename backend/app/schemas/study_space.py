from datetime import datetime

from pydantic import BaseModel


class StudySpaceCard(BaseModel):
    """The lightweight library card (IMPROVEMENTS.md). Deliberately small — no graph, no
    concepts, no previews — so the library stays instant and the payload tiny."""

    id: str
    title: str  # AI title when present, else a cleaned-up filename
    subject: str | None
    concept_count: int
    status: str
    last_studied_at: datetime | None
    # 0..1 — how much of this space the student has actually learned (mean mastery across its
    # concepts, with never-studied concepts counting as 0). Added for the library card's progress
    # indicator (DESIGN.md): a read-only projection of data the student model already stores, not
    # new business logic. Computed for every space in one grouped aggregate, so the library stays
    # a small constant number of queries rather than one per card.
    progress: float = 0.0


class StudySpaceDetail(BaseModel):
    id: str
    filename: str
    title: str
    description: str | None
    subject: str | None
    estimated_duration_minutes: int | None
    dominant_topics: list[str]
    concept_count: int
    status: str
    uploaded_at: datetime
    last_studied_at: datetime | None


class DeleteAccepted(BaseModel):
    """Deletion responds immediately (202): the space is marked deleted and hidden from the
    library at once, while the heavy cleanup runs asynchronously (IMPROVEMENTS.md)."""

    id: str
    status: str
