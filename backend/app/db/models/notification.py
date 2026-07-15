import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class NotificationQueueItem(Base):
    """Outbox for the Wear OS delivery loop — the scheduler enqueues, the watch polls/consumes.
    `reason` (FINAL_STEP Part 4): every notification must answer "why now/why this/why for this
    student" — a JSON-encoded copy of the orchestrator's explanation at decision time, so the
    answer is the literal decision trace, not a rationalization generated after the fact."""

    __tablename__ = "notifications_queue"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    content_item_id: Mapped[str] = mapped_column(String(36), ForeignKey("content_items.id"), index=True)
    # queued | delivered | responded | dismissed | saved | skipped | expired
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
