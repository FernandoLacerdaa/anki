import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class ExpansionOpportunity(Base):
    """A piece of surrounding knowledge worth teaching about ONE concept, beyond what the notes
    say (FEATURES.md's Knowledge Expansion Engine).

    This is the replacement for `ConnectionOpportunity`. The difference is the whole point of the
    refactor: a connection was a *pair* of concepts from different documents, discovered by
    searching for overlap; an expansion is a *single* concept plus expertise the LLM brings to it
    (a hidden assumption, a geometric reading, a failure mode). One concept, not two documents.

    Stores opportunities, not lessons — the Teacher Agent turns these into actual content when it
    teaches the concept, exactly as it did with connection opportunities.
    """

    __tablename__ = "expansion_opportunities"
    __table_args__ = (
        # One expansion per (concept, type): a concept has at most one "hidden_intuition"
        # expansion, so re-running the engine enriches rather than duplicates.
        UniqueConstraint("concept_id", "expansion_type", name="uq_expansion_concept_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)

    # One of pipeline/knowledge_expansion/types.py EXPANSION_TYPES.
    expansion_type: Mapped[str] = mapped_column(String(48), index=True)
    title: Mapped[str] = mapped_column(String(512))
    # The knowledge itself — the thing the professor would say, not a pointer to it.
    insight: Mapped[str] = mapped_column(Text)
    teaching_angle: Mapped[str] = mapped_column(Text)

    educational_value: Mapped[float] = mapped_column(Float)
    difficulty: Mapped[str] = mapped_column(String(32))

    # pending -> approved | rejected. Status only; generation is the Teacher Agent's job.
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    # Set once the Teacher Agent has actually taught this expansion, so the engine and the
    # orchestrator can prefer not-yet-taught knowledge.
    taught: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
