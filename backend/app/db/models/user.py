import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # scrypt hash (app/auth/passwords.py). Null for an account nobody can sign in to — the local
    # `default@local` user from before accounts existed, until its data is claimed (app/auth/claim.py).
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Set once the student types the code we emailed to this address (app/accounts/email_verification.py).
    # Unverified accounts work normally; this only tells the app to offer "confirm your email", so a
    # mistyped address is caught while its owner can still fix it — not when they need a reset.
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Lessons per day that close the daily goal ring (1 Casual / 3 Regular / 5 Serious / 10 Intense).
    # Engagement only — it never changes what is taught, only what counts as "done for today".
    daily_goal: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
