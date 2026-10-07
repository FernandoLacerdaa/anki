import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class Achievement(Base):
    """An achievement the student has earned. Definitions live in code (app/engagement/achievements);
    this row records only THAT it was earned, when, and whether it has been celebrated yet.

    Stored rather than recomputed because a badge, once earned, must not vanish if the count behind it
    ever drops (a deleted Study Space takes its review history with it), and because "celebrate this
    once" needs memory: `seen_at` is null until a client has shown the moment.
    """

    __tablename__ = "achievements"
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_achievement_user_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    key: Mapped[str] = mapped_column(String(64))
    unlocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
