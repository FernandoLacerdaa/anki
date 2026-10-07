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
    # Which shelf this space sits on, or null for unfiled. Organizational only — it never affects
    # what is taught (see db/models/folder.py).
    folder_id: str | None = None
    # 0..1 — how much of this space the student has actually learned (mean mastery across its
    # concepts, with never-studied concepts counting as 0). Added for the library card's progress
    # indicator (DESIGN.md): a read-only projection of data the student model already stores, not
    # new business logic. Computed for every space in one grouped aggregate, so the library stays
    # a small constant number of queries rather than one per card.
    progress: float = 0.0


class StudySpaceDetail(BaseModel):
    """One Study Space's home (NEW_STRUCTURE.MD §21): everything needed to answer "where am I in
    this subject, and what's next" in a single call, so the watch renders the space overview
    without a second round trip."""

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
    # 0..1, same definition as the library card's: mean mastery across this space's concepts.
    progress: float = 0.0
    # How many of this space's concepts have reached "understood" or beyond. The honest companion
    # to `progress` — a mean can look healthy while nothing is actually solid yet.
    concepts_mastered: int = 0
    # The name of the concept this space would teach next, from the same deterministic orchestrator
    # that serves the lesson — so the overview and the lesson can never disagree. None when the
    # space has nothing left to teach right now.
    next_concept: str | None = None


class DeleteAccepted(BaseModel):
    """Deletion responds immediately (202): the space is marked deleted and hidden from the
    library at once, while the heavy cleanup runs asynchronously (IMPROVEMENTS.md)."""

    id: str
    status: str


class ConceptRef(BaseModel):
    concept_id: str
    name: str


class StudySpaceProgress(BaseModel):
    """How far along one subject is, in a shape a person can read at a glance.

    This replaced a force-directed graph of every concept the student owned, across every subject,
    which reached 326 nodes and could not be read on any screen. Three numbers and three short
    lists answer the questions the graph was supposed to: how much have I learned, what comes next,
    and what am I forgetting.
    """

    study_space_id: str
    title: str
    progress: float  # 0..1, mean mastery across the space's concepts
    concept_count: int

    # Every concept is in exactly one bucket, so the three always add up to concept_count.
    mastered: int  # understood or beyond
    learning: int  # started, not yet understood (including forgotten ones)
    not_started: int

    # Capped and short on purpose. A list of fifty is a list nobody reads.
    up_next: list[ConceptRef]  # what the learning path would teach next, in order
    needs_review: list[ConceptRef]  # FSRS says it's due, or it has been forgotten
    recently_mastered: list[ConceptRef]
