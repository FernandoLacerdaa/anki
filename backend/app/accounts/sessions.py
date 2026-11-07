from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.accounts.tokens import new_token, token_hash
from app.config import get_settings
from app.core.time_utils import ensure_aware
from app.db.models import AuthSession, User

DEVICES = ("phone", "watch", "web")

# Sliding expiry is refreshed at most this often. Writing `last_used_at` on every request would turn
# every read into a write — and on SQLite a write is a lock that a running ingestion is also holding.
_TOUCH_EVERY = timedelta(hours=1)


def create_session(db: Session, user: User, device: str) -> str:
    """Signs a device in and returns its token — the only time the plain token exists server-side."""
    token = new_token()
    now = datetime.now(timezone.utc)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=token_hash(token),
            device=device if device in DEVICES else "phone",
            created_at=now,
            last_used_at=now,
            expires_at=now + _idle_window(),
        )
    )
    db.commit()
    return token


def resolve_session(db: Session, token: str) -> AuthSession | None:
    """The live session for this token, or None if it is unknown or has expired."""
    session = db.query(AuthSession).filter(AuthSession.token_hash == token_hash(token)).first()
    if session is None:
        return None
    now = datetime.now(timezone.utc)
    if ensure_aware(session.expires_at) <= now:
        db.delete(session)
        db.commit()
        return None
    if now - ensure_aware(session.last_used_at) >= _TOUCH_EVERY:
        session.last_used_at = now
        session.expires_at = now + _idle_window()
        db.commit()
    return session


def _idle_window() -> timedelta:
    return timedelta(days=get_settings().session_idle_days)
