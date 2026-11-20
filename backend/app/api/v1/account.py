from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.accounts import email_verification, limits, throttle
from app.accounts.deletion import begin_deletion
from app.accounts.deps import get_current_session, get_current_user
from app.accounts.passwords import hash_password, verify_password
from app.api.v1.auth import check_new_password, valid_email
from app.config import get_settings
from app.core.queue.base import TaskQueue
from app.db.models import AuthSession, Concept, Document, Folder, ReviewLog, ReviewState, User
from app.dependencies import get_db, get_task_queue
from app.schemas.account import (
    AccountDeleteRequest,
    AccountResponse,
    DeviceResponse,
    EmailChangeRequest,
    EmailCodeRequest,
    EmailCodeResponse,
    LimitsResponse,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    UsageResponse,
)

_TOO_MANY = "Too many attempts. Wait a few minutes and try again."

router = APIRouter(prefix="/account", tags=["account"])


def _usage(db: Session, user: User, limit: limits.Limit) -> UsageResponse:
    current = limits.usage(db, user, limit)
    return UsageResponse(
        used=current.used, limit=current.limit, window_days=current.window_days, next_free_at=current.next_free_at
    )


@router.get("", response_model=AccountResponse)
async def get_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> AccountResponse:
    """Who is signed in, and how much of each limit they have used — what the phone's Account
    screen shows, so a limit is visible before it is hit."""
    return AccountResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        email_verified=user.email_verified_at is not None,
        created_at=user.created_at,
        limits=LimitsResponse(
            uploads=_usage(db, user, limits.UPLOADS),
            lessons=_usage(db, user, limits.LESSONS),
            max_upload_mb=limits.max_upload_bytes() // (1024 * 1024),
        ),
        support_email=get_settings().support_email,
    )


@router.patch("", status_code=204)
async def update_profile(
    request: ProfileUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    user.display_name = (request.display_name or "").strip() or None
    db.commit()
    return Response(status_code=204)


@router.post("/email/send-code", status_code=202)
async def send_confirmation(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    """(Re)sends the code that confirms the account's current address."""
    if user.email_verified_at is not None:
        raise HTTPException(status_code=409, detail="Your email is already confirmed.")
    _charge_email(user)
    email_verification.send_code(db, user, user.email)
    return Response(status_code=202)


@router.post("/email/change", status_code=202)
async def change_email(
    request: EmailChangeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    """Sends a code to the NEW address. Nothing changes until that code comes back through
    /account/email/verify, so a typo can't move the account somewhere its owner can't read."""
    if not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=403, detail="Your password isn't right.")
    new_email = valid_email(request.new_email)
    if new_email == user.email:
        raise HTTPException(status_code=422, detail="That's already your email.")
    if db.query(User.id).filter(User.email == new_email).first() is not None:
        raise HTTPException(status_code=409, detail="Another account already uses that email.")
    _charge_email(user)
    email_verification.send_code(db, user, new_email)
    return Response(status_code=202)


@router.post("/email/verify", response_model=EmailCodeResponse)
async def verify_email(
    request: EmailCodeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> EmailCodeResponse:
    if throttle.email_code_guesses_by_user.blocked(user.id):
        raise HTTPException(status_code=429, detail=_TOO_MANY)
    outcome = email_verification.confirm(db, user, request.code)
    if outcome == "wrong":
        throttle.email_code_guesses_by_user.hit(user.id)
        raise HTTPException(status_code=400, detail="That code isn't right or has expired. Ask for a new one.")
    if outcome == "taken":
        raise HTTPException(status_code=409, detail="Another account started using that email. Try a different one.")
    return EmailCodeResponse(status=outcome, email=user.email)


def _charge_email(user: User) -> None:
    if throttle.email_codes_by_user.blocked(user.id):
        raise HTTPException(status_code=429, detail="We've sent several emails already. Wait an hour and try again.")
    throttle.email_codes_by_user.hit(user.id)


@router.get("/devices", response_model=list[DeviceResponse])
async def list_devices(
    current: AuthSession = Depends(get_current_session), db: Session = Depends(get_db)
) -> list[DeviceResponse]:
    sessions = (
        db.query(AuthSession)
        .filter(AuthSession.user_id == current.user_id)
        .order_by(AuthSession.last_used_at.desc(), AuthSession.id)
        .all()
    )
    return [
        DeviceResponse(
            id=s.id, device=s.device, created_at=s.created_at, last_used_at=s.last_used_at, current=s.id == current.id
        )
        for s in sessions
    ]


@router.delete("/devices/{session_id}", status_code=204)
async def sign_out_device(
    session_id: str, current: AuthSession = Depends(get_current_session), db: Session = Depends(get_db)
) -> Response:
    """Sign out one device — a lost watch, an old phone. Only this user's own devices."""
    target = db.get(AuthSession, session_id)
    if target is None or target.user_id != current.user_id:
        raise HTTPException(status_code=404, detail="Device not found")
    db.delete(target)
    db.commit()
    return Response(status_code=204)


@router.post("/devices/sign-out-others", status_code=204)
async def sign_out_other_devices(current: AuthSession = Depends(get_current_session), db: Session = Depends(get_db)) -> Response:
    """"Sign out everywhere else" — for a lost phone or a shared computer. This device stays in."""
    db.query(AuthSession).filter(AuthSession.user_id == current.user_id, AuthSession.id != current.id).delete(
        synchronize_session=False
    )
    db.commit()
    return Response(status_code=204)


@router.post("/password", status_code=204)
async def change_password(
    request: PasswordChangeRequest,
    current: AuthSession = Depends(get_current_session),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Changing the password signs every OTHER device out — the usual reason to change it is that
    someone else might know it. This device stays signed in."""
    if not verify_password(request.current_password, user.password_hash):
        raise HTTPException(status_code=403, detail="Your current password isn't right.")
    check_new_password(request.new_password, user.email)
    user.password_hash = hash_password(request.new_password)
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.id != current.id).delete(
        synchronize_session=False
    )
    db.commit()
    settings = get_settings()
    email_verification.send_quietly(
        user.email,
        f"Your {settings.app_name} password was changed",
        "Your password was just changed, and every other device was signed out.\n\n"
        f"If that wasn't you, reset your password from the sign-in screen and write to {settings.support_email}.",
    )
    return Response(status_code=204)


@router.get("/export")
async def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> JSONResponse:
    """Everything this account holds that a person would recognise as theirs, as one JSON file:
    the account, folders, every Study Space with its concepts and how well each is known, and the
    full answer history. Embeddings and generated lesson text are left out — they are derived from
    the uploads, not something the student gave us."""
    spaces = db.query(Document).filter(Document.user_id == user.id, Document.deleted_at.is_(None)).all()
    concepts = db.query(Concept).filter(Concept.user_id == user.id).all()
    states = {s.concept_id: s for s in db.query(ReviewState).filter(ReviewState.user_id == user.id).all()}
    by_space: dict[str, list[dict]] = {}
    for c in concepts:
        state = states.get(c.id)
        by_space.setdefault(c.document_id or "", []).append(
            {
                "id": c.id,
                "name": c.name,
                "summary": c.summary,
                "knowledge_state": state.knowledge_state if state else None,
                "last_reviewed_at": _iso(state.last_reviewed_at) if state else None,
                "due_at": _iso(state.due_at) if state else None,
            }
        )
    payload = {
        "exported_at": _iso(datetime.now(timezone.utc)),
        "account": {
            "email": user.email,
            "display_name": user.display_name,
            "created_at": _iso(user.created_at),
            "daily_goal": user.daily_goal,
        },
        "folders": [{"id": f.id, "name": f.name} for f in db.query(Folder).filter(Folder.user_id == user.id).all()],
        "study_spaces": [
            {
                "id": d.id,
                "title": d.title,
                "filename": d.filename,
                "subject": d.subject,
                "folder_id": d.folder_id,
                "uploaded_at": _iso(d.uploaded_at),
                "concepts": by_space.get(d.id, []),
            }
            for d in spaces
        ],
        "answers": [
            {"concept_id": r.concept_id, "response": r.response_type, "at": _iso(r.created_at)}
            for r in db.query(ReviewLog).filter(ReviewLog.user_id == user.id).order_by(ReviewLog.created_at).all()
        ],
    }
    return JSONResponse(
        payload, headers={"Content-Disposition": 'attachment; filename="my-data.json"', "Cache-Control": "no-store"}
    )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@router.post("/delete", status_code=202)
async def delete_my_account(
    request: AccountDeleteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    task_queue: TaskQueue = Depends(get_task_queue),
) -> Response:
    """Deletes the account and everything in it. The password is asked again because this can't be
    undone. Every device is signed out and the email is freed at once; the data is purged in the
    background (app/accounts/deletion.py)."""
    if not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=403, detail="That password isn't right.")
    begin_deletion(db, task_queue, user)
    return Response(status_code=202)

