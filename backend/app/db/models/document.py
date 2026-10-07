import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class Document(Base):
    """A Study Space (IMPROVEMENTS.md): one coherent learning context, created from one upload.

    The product concept is "Study Space", not "document" — but the row stays `Document` to avoid
    churning every API and test that already references it. A Study Space *is* a Document with the
    AI-generated metadata below, and its `id` is the scope key: a concept, its edges, its teaching
    opportunities and its expansions all belong to exactly one Study Space (dedup no longer merges
    across spaces), so the graph the Teacher Agent reasons over is always one coherent context.
    """

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    # Which shelf this space sits on in the library, or NULL for unfiled. Organizational only:
    # nothing in the learning pipeline reads it (see Folder's docstring). Deliberately nullable
    # and un-cascading — removing a shelf must not remove the books on it.
    folder_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("folders.id"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(512))
    storage_key: Mapped[str] = mapped_column(String(1024))
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    # uploaded -> processing -> processed -> error -> deleting (soft-deleted, async cleanup pending)
    status: Mapped[str] = mapped_column(String(32), default="uploaded", index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Study Space metadata — generated ONCE at ingestion by an LLM and stored permanently, never
    # recomputed per request (IMPROVEMENTS.md: the library must stay instant). NULL until the
    # metadata stage runs (or if it failed — a non-fatal enrichment).
    title: Mapped[str | None] = mapped_column(String(128), nullable=True)  # <=6 words, better than the filename
    description: Mapped[str | None] = mapped_column(Text, nullable=True)  # one sentence
    subject: Mapped[str | None] = mapped_column(String(128), nullable=True)
    estimated_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dominant_topics: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of strings
    concept_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    # Last time the student was taught anything from this space — drives the library's "Last
    # Studied" and lets the orchestrator prefer freshly-neglected spaces. Cheap to update, cheap
    # to read; never requires touching the graph.
    last_studied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Soft-delete marker: set instantly on the delete request so the UI can respond immediately,
    # while the expensive cleanup of chunks/concepts/artifacts runs asynchronously afterwards.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id"), index=True)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)  # serialized float vector
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
