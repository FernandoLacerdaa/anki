import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class AuthSession(Base):
    """One signed-in device. The client holds a random token; only its SHA-256 is stored, so a leaked
    database can't be replayed as logins. A row per device is what makes "sign out the watch" and
    "sign out everywhere" possible — a stateless token could only expire, never be revoked.

    `expires_at` slides forward as the device is used (see app/auth/sessions.py), so an app in daily
    use never logs out, while a lost phone's session dies on its own after the idle window.
    """

    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # "phone" | "watch" | "web" — shown in the device list so the student knows what to sign out.
    device: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WatchPairing(Base):
    """A watch asking to be signed in, without anyone typing on it.

    The watch creates a pairing and shows its short `code`; the student types that code into the
    signed-in phone app, which sets `user_id`. The watch, polling with its private `poll_secret`
    (stored hashed), then collects a session token of its own — once, after which the row is spent.
    The code alone is useless: it only ties a pairing to the account of whoever typed it in.
    """

    __tablename__ = "watch_pairings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code: Mapped[str] = mapped_column(String(8), index=True)
    poll_secret_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class UsageEvent(Base):
    """One costly thing a user did — an upload, a lesson served — counted against their limits.

    Kept as events rather than counters so limits are rolling windows ("10 uploads in any 30 days")
    with an honest answer to "when do I get one back?", and so deleting a Study Space never refunds
    the upload: the LLM work it cost has already been paid for.
    """

    __tablename__ = "usage_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # "upload" | "lesson"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class PasswordReset(Base):
    """A six-digit code emailed to someone who forgot their password. Only its hash is stored; it
    lasts 15 minutes, allows five guesses, and works once. Requesting a new code replaces the old."""

    __tablename__ = "password_resets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EmailVerification(Base):
    """A six-digit code proving someone reads an inbox: either the account's own address ("confirm
    your email") or a new one they asked to switch to. `email` is the address the code was sent to;
    the account's email only changes once that code comes back. One live code per user; hashed;
    30 minutes; five guesses."""

    __tablename__ = "email_verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    email: Mapped[str] = mapped_column(String(255))
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
