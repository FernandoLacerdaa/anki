import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class ConnectionOpportunity(Base):
    """The "Teacher Queue" (Step4 Milestone3): a discovered, LLM-validated educational
    connection between two concepts, waiting to be turned into actual content by the Teacher
    Agent — a future milestone, not this one. This table stores opportunities, not lessons."""

    __tablename__ = "connection_opportunities"
    __table_args__ = (
        UniqueConstraint("concept_a_id", "concept_b_id", name="uq_connection_opportunity_pair"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    concept_a_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    concept_b_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)

    connection_type: Mapped[str] = mapped_column(String(64), index=True)
    evidence: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)

    educational_value: Mapped[float] = mapped_column(Float)
    transfer_potential: Mapped[float] = mapped_column(Float)
    estimated_learning_gain: Mapped[float] = mapped_column(Float)
    suggested_teaching_angle: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(32))

    # full deterministic ScoreBreakdown (components + contributions + total), JSON-encoded —
    # explainability per Milestone3's "every score must be explainable"
    score_breakdown: Mapped[str] = mapped_column(Text)

    # pending -> approved | rejected. Never anything beyond status here — generation is a
    # different milestone's job entirely.
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
