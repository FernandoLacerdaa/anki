"""Forgot password: a six-digit code by email, then a new password.

The code is short because a person types it from an email; what makes it safe is that it lasts 15
minutes, allows five wrong guesses before it dies, works once, and is stored only as a hash. Asking
for a code answers the same way whether or not the email has an account, so the form can't be used
to find out who is signed up.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy.orm import Session

from app.accounts.passwords import hash_password
from app.core.email.factory import get_email_client
from app.core.time_utils import ensure_aware
from app.db.models import AuthSession, PasswordReset, User

logger = structlog.get_logger()

CODE_MINUTES = 15
MAX_ATTEMPTS = 5


def request_reset(db: Session, email: str) -> None:
    user = db.query(User).filter(User.email == email).first()
    if user is None or user.password_hash is None:
        return  # same response as success — see the module docstring

    db.query(PasswordReset).filter(PasswordReset.user_id == user.id).delete(synchronize_session=False)
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(
        PasswordReset(
            user_id=user.id,
            code_hash=_hash(user.id, code),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=CODE_MINUTES),
        )
    )
    db.commit()
    try:
        get_email_client().send(
            to=user.email,
            subject=f"Your password reset code: {code}",
            body=(
                f"Your code is {code}.\n\n"
                f"Type it in the app to choose a new password. It works for {CODE_MINUTES} minutes.\n\n"
                "If you didn't ask for this, you can ignore this email — your password hasn't changed."
            ),
        )
    except Exception as exc:  # noqa: BLE001 - a mail outage must not reveal whether the account exists
        logger.error("password_reset.email_failed", error=str(exc))


def reset_password(db: Session, email: str, code: str, new_password: str) -> User | None:
    """Sets the new password and signs every device out. None if the code is wrong or spent."""
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        return None
    reset = db.query(PasswordReset).filter(PasswordReset.user_id == user.id).first()
    if reset is None or ensure_aware(reset.expires_at) <= datetime.now(timezone.utc):
        return None

    if not secrets.compare_digest(reset.code_hash, _hash(user.id, "".join(ch for ch in code if ch.isdigit()))):
        reset.attempts += 1
        if reset.attempts >= MAX_ATTEMPTS:
            db.delete(reset)
        db.commit()
        return None

    user.password_hash = hash_password(new_password)
    # The code arrived in this inbox, which is exactly what confirming an email proves.
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(timezone.utc)
    db.delete(reset)
    # Whoever knew the old password is signed out everywhere.
    db.query(AuthSession).filter(AuthSession.user_id == user.id).delete(synchronize_session=False)
    db.commit()
    return user


def _hash(user_id: str, code: str) -> str:
    # Salted with the user id, so equal codes for two users don't share a hash.
    return hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()
