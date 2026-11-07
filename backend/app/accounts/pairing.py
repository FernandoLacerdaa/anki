"""Signing a watch in without typing on it.

1. The watch calls `start` and shows the short code it gets back.
2. The student types that code into the phone app, already signed in — `confirm` ties the pairing to
   their account.
3. The watch has been polling with its private secret; `poll` now hands it a session of its own,
   exactly once.

The code is short because a person types it; the secret is long because only the watch holds it.
Knowing a code gets you nothing: it can only attach a watch to the account of whoever types it in.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.accounts.sessions import create_session
from app.accounts.tokens import new_token, token_hash
from app.config import get_settings
from app.core.time_utils import ensure_aware
from app.db.models import User, WatchPairing

# No 0/O, 1/I/L: a code read off a 1.2-inch screen must not be ambiguous.
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
POLL_INTERVAL_SECONDS = 3


@dataclass(frozen=True)
class Started:
    code: str
    poll_secret: str
    expires_at: datetime


def start(db: Session) -> Started:
    now = datetime.now(timezone.utc)
    # Spent and expired pairings are useless; clearing them here keeps the table tiny without a job.
    db.query(WatchPairing).filter(WatchPairing.expires_at < now - timedelta(days=1)).delete(synchronize_session=False)

    while True:
        code = "".join(secrets.choice(_ALPHABET) for _ in range(CODE_LENGTH))
        clash = (
            db.query(WatchPairing.id)
            .filter(WatchPairing.code == code, WatchPairing.expires_at > now, WatchPairing.claimed_at.is_(None))
            .first()
        )
        if clash is None:
            break

    poll_secret = new_token()
    expires_at = now + timedelta(minutes=get_settings().pairing_code_minutes)
    db.add(WatchPairing(code=code, poll_secret_hash=token_hash(poll_secret), created_at=now, expires_at=expires_at))
    db.commit()
    return Started(code=code, poll_secret=poll_secret, expires_at=expires_at)


def normalize_code(raw: str) -> str:
    """What the student typed → the stored code: case, spaces and dashes don't matter."""
    return "".join(ch for ch in raw.upper() if ch.isalnum())


def confirm(db: Session, raw_code: str, user: User) -> bool:
    """Attach the waiting watch to this account. False if no live, unclaimed pairing has this code."""
    now = datetime.now(timezone.utc)
    pairing = (
        db.query(WatchPairing)
        .filter(
            WatchPairing.code == normalize_code(raw_code),
            WatchPairing.expires_at > now,
            WatchPairing.user_id.is_(None),
        )
        .first()
    )
    if pairing is None:
        return False
    pairing.user_id = user.id
    db.commit()
    return True


def poll(db: Session, poll_secret: str) -> tuple[str, str | None, User | None]:
    """("pending", …) while waiting; ("paired", token, user) once — after which the pairing is spent
    and further polls say "expired"; ("expired", …) when the code timed out or is unknown."""
    pairing = db.query(WatchPairing).filter(WatchPairing.poll_secret_hash == token_hash(poll_secret)).first()
    now = datetime.now(timezone.utc)
    if pairing is None or pairing.claimed_at is not None:
        return "expired", None, None
    if pairing.user_id is None:
        return ("expired" if ensure_aware(pairing.expires_at) <= now else "pending"), None, None

    user = db.get(User, pairing.user_id)
    if user is None:
        return "expired", None, None
    pairing.claimed_at = now
    db.commit()
    return "paired", create_session(db, user, "watch"), user
