import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class ReviewState(Base):
    """Student model state per (user, concept) — not per card. A concept can be taught via
    many interchangeable content_items; mastery is tracked at the concept level. Extended per
    docs/intelligence-layer-design.md §1-2 (Step 4 Milestone 1): FSRS core fields plus
    deterministic/probabilistic composites and the derived knowledge_state. Session-scoped
    fields (mental_fatigue, cognitive_load, preferred_learning_style) are per-user, not
    per-concept, and live in a separate table introduced in a later milestone — not needed yet."""

    __tablename__ = "review_state"
    __table_args__ = (UniqueConstraint("user_id", "concept_id", name="uq_review_state_user_concept"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)

    # FSRS core (py-fsrs Card, serialized field-by-field rather than as one JSON blob so the
    # scoring function, Step4 §4, can query stability/retrievability directly).
    stability: Mapped[float] = mapped_column(Float, default=0.0)
    difficulty: Mapped[float] = mapped_column(Float, default=0.0)
    retrievability: Mapped[float] = mapped_column(Float, default=0.0)
    reps: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)
    fsrs_state: Mapped[int] = mapped_column(Integer, default=1)  # fsrs.State enum value
    fsrs_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Composites (docs/intelligence-layer-design.md §1)
    mental_model_maturity: Mapped[float] = mapped_column(Float, default=0.0)
    transfer_ability: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    curiosity: Mapped[float] = mapped_column(Float, default=0.0)
    concept_confusion: Mapped[float] = mapped_column(Float, default=0.0)
    misconception_pressure: Mapped[int] = mapped_column(Integer, default=0)
    mastery: Mapped[float] = mapped_column(Float, default=0.0)
    explanation_attempts: Mapped[int] = mapped_column(Integer, default=0)

    # Derived state (docs/intelligence-layer-design.md §2)
    knowledge_state: Mapped[str] = mapped_column(String(32), default="unknown")
    misconceived: Mapped[bool] = mapped_column(Boolean, default=False)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReviewLog(Base):
    """Every presentation + response event — source of truth for FSRS updates and analytics."""

    __tablename__ = "review_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    content_item_id: Mapped[str] = mapped_column(String(36), ForeignKey("content_items.id"), index=True)
    # knew_it | didnt_know | interesting | explain_more
    response_type: Mapped[str] = mapped_column(String(32))
    response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
