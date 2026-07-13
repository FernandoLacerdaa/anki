import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class ContentItem(Base):
    """A generated, cached teaching artifact for (concept, content_type) — reused across review cycles."""

    __tablename__ = "content_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    # recall | deep_question | why_question | connection | analogy | common_mistake (MVP subset)
    content_type: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[str] = mapped_column(Text)  # rendered text/JSON the watch displays as-is
    # grounded | inferred | general_knowledge
    grounding: Mapped[str] = mapped_column(String(32), default="inferred")
    model_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
