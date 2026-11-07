"""Move the pre-accounts library into a real account — run once, after signing up:

    python -m app.accounts.claim you@example.com          (or: make claim EMAIL=you@example.com)

Before accounts, everything belonged to `default@local`, a user nobody can sign in as. This hands
every row it owns to the named account, then removes it. Safe to run twice: the second run finds no
`default@local` and does nothing.
"""

import sys

from sqlalchemy.orm import Session

from app.db.base import Base, SessionLocal
from app.db.models import Achievement, User

LEGACY_EMAIL = "default@local"


def claim(db: Session, email: str) -> int:
    """Returns how many rows changed hands. Raises LookupError if the account doesn't exist."""
    target = db.query(User).filter(User.email == email.strip().lower()).first()
    if target is None:
        raise LookupError(f"No account for {email} — sign up in the phone app first.")
    legacy = db.query(User).filter(User.email == LEGACY_EMAIL).first()
    if legacy is None or legacy.id == target.id:
        return 0

    # A badge earned under both users would break (user_id, key) uniqueness; keep the earlier one.
    legacy_keys = {key for (key,) in db.query(Achievement.key).filter(Achievement.user_id == legacy.id).all()}
    if legacy_keys:
        db.query(Achievement).filter(Achievement.user_id == target.id, Achievement.key.in_(legacy_keys)).delete(
            synchronize_session=False
        )

    moved = 0
    for table in Base.metadata.sorted_tables:
        if table.name != "users" and "user_id" in table.c:
            result = db.execute(table.update().where(table.c.user_id == legacy.id).values(user_id=target.id))
            moved += result.rowcount or 0
    target.daily_goal = legacy.daily_goal
    db.delete(legacy)
    db.commit()
    return moved


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m app.accounts.claim you@example.com")
    session = SessionLocal()
    try:
        count = claim(session, sys.argv[1])
    except LookupError as exc:
        sys.exit(str(exc))
    finally:
        session.close()
    print(f"Moved {count} rows into {sys.argv[1]}." if count else "Nothing to claim.")
