"""Proving an inbox: "confirm your email", and switching the account to a new address.

Both send a six-digit code to an address and wait for it to come back. The account's email only
changes once the new address has proved it receives mail — otherwise one typo would lock the student
out of password resets for good. Codes are hashed, last 30 minutes, allow five guesses, and only one
is live per account (asking again replaces it).

Sending is best effort: a mail outage is logged, never turned into a failed sign-up.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal

import structlog
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.email.factory import get_email_client
from app.core.time_utils import ensure_aware
from app.db.models import EmailVerification, User

logger = structlog.get_logger()

CODE_MINUTES = 30
MAX_ATTEMPTS = 5

Outcome = Literal["verified", "changed", "taken", "wrong"]


def send_code(db: Session, user: User, email: str) -> None:
    """Emails a code to `email` — the account's own address, or one it wants to switch to."""
    db.query(EmailVerification).filter(EmailVerification.user_id == user.id).delete(synchronize_session=False)
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(
        EmailVerification(
            user_id=user.id,
            email=email,
            code_hash=_hash(user.id, email, code),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=CODE_MINUTES),
        )
    )
    db.commit()

    app = get_settings().app_name
    if email == user.email:
        subject = f"Confirm your email for {app}: {code}"
        body = (
            f"Your code is {code}.\n\n"
            f"Type it in the {app} app (Account → Confirm your email). It works for {CODE_MINUTES} minutes.\n\n"
            "Confirming means you can always reset your password if you forget it."
        )
    else:
        subject = f"Confirm your new email for {app}: {code}"
        body = (
            f"Your code is {code}.\n\n"
            f"Type it in the {app} app to finish moving your account to this address. "
            f"It works for {CODE_MINUTES} minutes.\n\n"
            "If you didn't ask for this, ignore this email — nothing changes until the code is used."
        )
    send_quietly(email, subject, body)


def confirm(db: Session, user: User, code: str) -> Outcome:
    pending = db.query(EmailVerification).filter(EmailVerification.user_id == user.id).first()
    if pending is None or ensure_aware(pending.expires_at) <= datetime.now(timezone.utc):
        return "wrong"
    digits = "".join(ch for ch in code if ch.isdigit())
    if not secrets.compare_digest(pending.code_hash, _hash(user.id, pending.email, digits)):
        pending.attempts += 1
        if pending.attempts >= MAX_ATTEMPTS:
            db.delete(pending)
        db.commit()
        return "wrong"

    target = pending.email
    db.delete(pending)
    if target == user.email:
        user.email_verified_at = datetime.now(timezone.utc)
        db.commit()
        return "verified"

    # Someone may have signed up with this address since the code was sent.
    if db.query(User.id).filter(User.email == target, User.id != user.id).first() is not None:
        db.commit()
        return "taken"
    old = user.email
    user.email = target
    user.email_verified_at = datetime.now(timezone.utc)
    db.commit()
    app = get_settings().app_name
    send_quietly(
        old,
        f"Your {app} email was changed",
        f"Your {app} account now signs in with {target} instead of this address.\n\n"
        f"If that wasn't you, write to {get_settings().support_email} straight away.",
    )
    return "changed"


def send_quietly(to: str, subject: str, body: str) -> None:
    """Security notices and codes: a mail outage is logged, never surfaced as a failed request."""
    try:
        get_email_client().send(to=to, subject=subject, body=body)
    except Exception as exc:  # noqa: BLE001
        logger.error("email.send_failed", subject=subject, error=str(exc))


def _hash(user_id: str, email: str, code: str) -> str:
    # Bound to the address too, so a code for one address can't confirm another.
    return hashlib.sha256(f"{user_id}:{email}:{code}".encode()).hexdigest()
