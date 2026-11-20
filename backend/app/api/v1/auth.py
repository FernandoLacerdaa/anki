import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.accounts import email_verification, pairing, password_reset, throttle
from app.accounts.deletion import begin_deletion
from app.accounts.deps import get_current_session, get_current_user
from app.accounts.passwords import MAX_LENGTH, MIN_LENGTH, hash_password, verify_password, weakness
from app.accounts.sessions import create_session
from app.db.models import AuthSession, User
from app.core.queue.base import TaskQueue
from app.dependencies import get_db, get_task_queue
from app.schemas.account import (
    PairingConfirmRequest,
    PairingPollRequest,
    PairingPollResponse,
    PairingStartResponse,
    PasswordForgotRequest,
    PasswordResetRequest,
    SessionResponse,
    SignInRequest,
    SignUpRequest,
    UserResponse,
    WebDeleteRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TOO_MANY = "Too many attempts. Wait a few minutes and try again."


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _user(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        email_verified=user.email_verified_at is not None,
    )


def valid_email(raw: str) -> str:
    email = raw.strip().lower()
    if not _EMAIL.match(email):
        raise HTTPException(status_code=422, detail="That doesn't look like an email address.")
    return email


def check_new_password(password: str, email: str | None = None) -> None:
    if len(password) < MIN_LENGTH:
        raise HTTPException(status_code=422, detail=f"Use at least {MIN_LENGTH} characters for your password.")
    if len(password) > MAX_LENGTH:
        raise HTTPException(status_code=422, detail=f"Use at most {MAX_LENGTH} characters for your password.")
    problem = weakness(password, email)
    if problem:
        raise HTTPException(status_code=422, detail=problem)


@router.post("/signup", response_model=SessionResponse, status_code=201)
async def sign_up(request: SignUpRequest, http: Request, db: Session = Depends(get_db)) -> SessionResponse:
    """Creates an account and signs this device in. Emails are case-insensitive and unique."""
    ip = _client(http)
    if throttle.signups_by_ip.blocked(ip):
        raise HTTPException(status_code=429, detail=_TOO_MANY)

    email = valid_email(request.email)
    check_new_password(request.password, email)
    if db.query(User.id).filter(User.email == email).first() is not None:
        raise HTTPException(status_code=409, detail="There's already an account with this email. Sign in instead.")

    throttle.signups_by_ip.hit(ip)
    display_name = (request.display_name or "").strip() or None
    user = User(email=email, display_name=display_name, password_hash=hash_password(request.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    # The confirmation code goes out now, while the student is still looking at the app.
    email_verification.send_code(db, user, user.email)
    return SessionResponse(token=create_session(db, user, request.device), user=_user(user))


@router.post("/signin", response_model=SessionResponse)
async def sign_in(request: SignInRequest, http: Request, db: Session = Depends(get_db)) -> SessionResponse:
    """One message for every failure — wrong password and unknown email look the same, so the
    endpoint can't be used to find out who has an account."""
    email = request.email.strip().lower()
    ip = _client(http)
    if throttle.failed_logins_by_email.blocked(email) or throttle.failed_logins_by_ip.blocked(ip):
        raise HTTPException(status_code=429, detail=_TOO_MANY)

    user = db.query(User).filter(User.email == email).first()
    if not verify_password(request.password, user.password_hash if user else None):
        throttle.failed_logins_by_email.hit(email)
        throttle.failed_logins_by_ip.hit(ip)
        raise HTTPException(status_code=401, detail="Wrong email or password.")

    throttle.failed_logins_by_email.clear(email)
    return SessionResponse(token=create_session(db, user, request.device), user=_user(user))


@router.post("/signout", status_code=204)
async def sign_out(session: AuthSession = Depends(get_current_session), db: Session = Depends(get_db)) -> Response:
    """Signs out this device only. Its token stops working immediately."""
    db.delete(session)
    db.commit()
    return Response(status_code=204)


@router.post("/watch/start", response_model=PairingStartResponse, status_code=201)
async def watch_start(http: Request, db: Session = Depends(get_db)) -> PairingStartResponse:
    """Called by a signed-out watch: returns the code to show on screen, and the secret the watch
    keeps to collect its session once the code has been typed into the phone."""
    ip = _client(http)
    if throttle.pairings_by_ip.blocked(ip):
        raise HTTPException(status_code=429, detail=_TOO_MANY)
    throttle.pairings_by_ip.hit(ip)
    started = pairing.start(db)
    return PairingStartResponse(
        code=started.code,
        poll_secret=started.poll_secret,
        expires_at=started.expires_at,
        interval_seconds=pairing.POLL_INTERVAL_SECONDS,
    )


@router.post("/watch/poll", response_model=PairingPollResponse)
async def watch_poll(request: PairingPollRequest, db: Session = Depends(get_db)) -> PairingPollResponse:
    status, token, user = pairing.poll(db, request.poll_secret)
    if status != "paired":
        return PairingPollResponse(status=status)
    return PairingPollResponse(status="paired", token=token, user=_user(user))


@router.post("/watch/confirm", status_code=204)
async def watch_confirm(
    request: PairingConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Called by the signed-in phone with the code the watch is showing."""
    if throttle.pairing_guesses_by_user.blocked(user.id):
        raise HTTPException(status_code=429, detail=_TOO_MANY)
    if not pairing.confirm(db, request.code, user):
        throttle.pairing_guesses_by_user.hit(user.id)
        raise HTTPException(
            status_code=404,
            detail="That code didn't match. Check the code on your watch — it changes every few minutes.",
        )
    return Response(status_code=204)


@router.post("/password/forgot", status_code=202)
async def forgot_password(request: PasswordForgotRequest, http: Request, db: Session = Depends(get_db)) -> Response:
    """Emails a six-digit code. Always 202 — the same answer whether or not the email has an
    account, so this can't be used to find out who is signed up."""
    email = request.email.strip().lower()
    ip = _client(http)
    if throttle.reset_requests_by_email.blocked(email) or throttle.reset_requests_by_ip.blocked(ip):
        raise HTTPException(status_code=429, detail=_TOO_MANY)
    throttle.reset_requests_by_email.hit(email)
    throttle.reset_requests_by_ip.hit(ip)
    password_reset.request_reset(db, email)
    return Response(status_code=202)


@router.post("/password/reset", response_model=SessionResponse)
async def reset_password(request: PasswordResetRequest, db: Session = Depends(get_db)) -> SessionResponse:
    """The code from the email plus a new password. Signs every device out — including any the
    old password was used on — and signs THIS device back in."""
    check_new_password(request.new_password, request.email.strip().lower())
    user = password_reset.reset_password(db, request.email.strip().lower(), request.code, request.new_password)
    if user is None:
        raise HTTPException(
            status_code=400,
            detail="That code isn't right or has expired. Ask for a new one.",
        )
    return SessionResponse(token=create_session(db, user, request.device), user=_user(user))


@router.post("/delete-account", status_code=202)
async def delete_account_from_web(
    request: WebDeleteRequest,
    http: Request,
    db: Session = Depends(get_db),
    task_queue: TaskQueue = Depends(get_task_queue),
) -> Response:
    """The public web form Google Play requires (/delete-account), for someone who no longer has
    the app installed: email + password, no session. Same deletion as the in-app button."""
    ip = _client(http)
    email = request.email.strip().lower()
    if throttle.web_deletions_by_ip.blocked(ip) or throttle.failed_logins_by_email.blocked(email):
        raise HTTPException(status_code=429, detail=_TOO_MANY)
    throttle.web_deletions_by_ip.hit(ip)
    user = db.query(User).filter(User.email == email).first()
    if not verify_password(request.password, user.password_hash if user else None):
        throttle.failed_logins_by_email.hit(email)
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    begin_deletion(db, task_queue, user)
    return Response(status_code=202)
