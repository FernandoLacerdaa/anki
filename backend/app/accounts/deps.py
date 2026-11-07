from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.accounts.sessions import resolve_session
from app.db.base import get_db
from app.db.models import AuthSession, User

_bearer = HTTPBearer(auto_error=False)

_SIGNED_OUT = HTTPException(
    status_code=401,
    detail="Please sign in again.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> AuthSession:
    """The signed-in device making this request. Every API route except sign-up, sign-in and the
    watch's own pairing calls depends on this; a missing, unknown or expired token is a 401, which
    the apps treat as "show the sign-in screen"."""
    if credentials is None or not credentials.credentials:
        raise _SIGNED_OUT
    session = resolve_session(db, credentials.credentials)
    if session is None:
        raise _SIGNED_OUT
    return session


def get_current_user(
    session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, session.user_id)
    if user is None:
        raise _SIGNED_OUT
    return user
