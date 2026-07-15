import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class ContentItem(Base):
    """A generated, cached teaching artifact for (concept, content_type) — reused across review cycles.

    Since the multi-opportunity pass, a document's ingestion produces *many* of these rather than
    one insight, and they double as the pool that Skip draws its next explanation from. Two
    columns support that:

    * `strategy` — which teaching strategy produced it (see pipeline/generation/strategies.py).
      Recording it is what lets the selector guarantee the next explanation is a genuinely
      different *way of thinking*, not the same angle reworded.
    * `document_id` — the source document, so Skip can offer another opportunity from the same
      material. Derivable via the concept today, but only while a concept has exactly one source
      document, which stops being true the moment two documents merge into one concept.
    """

    __tablename__ = "content_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    # recall | deep_question | why_question | connection | analogy | common_mistake (MVP subset)
    content_type: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[str] = mapped_column(Text)  # rendered text/JSON the watch displays as-is
    # The teaching strategy behind this artifact — NULL for items generated before strategies
    # existed, which the selector treats as "no strategy history", not as a strategy named NULL.
    strategy: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    document_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("documents.id"), nullable=True, index=True)
    # grounded | inferred | general_knowledge
    grounding: Mapped[str] = mapped_column(String(32), default="inferred")
    model_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
