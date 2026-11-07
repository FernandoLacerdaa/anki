from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.accounts import limits
from app.accounts.deletion import delete_account
from app.accounts.deps import get_current_session, get_current_user
from app.accounts.passwords import hash_password, verify_password
from app.api.v1.auth import check_new_password
from app.core.queue.base import TaskQueue
from app.db.models import AuthSession, User
from app.dependencies import get_db, get_task_queue
from app.schemas.account import (
    AccountDeleteRequest,
    AccountResponse,
    DeviceResponse,
    LimitsResponse,
    PasswordChangeRequest,
    UsageResponse,
)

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
        created_at=user.created_at,
        limits=LimitsResponse(
            uploads=_usage(db, user, limits.UPLOADS),
            lessons=_usage(db, user, limits.LESSONS),
            max_upload_mb=limits.max_upload_bytes() // (1024 * 1024),
        ),
    )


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
    check_new_password(request.new_password)
    user.password_hash = hash_password(request.new_password)
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.id != current.id).delete(
        synchronize_session=False
    )
    db.commit()
    return Response(status_code=204)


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
    db.query(AuthSession).filter(AuthSession.user_id == user.id).delete(synchronize_session=False)
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.password_hash = None
    db.commit()
    task_queue.enqueue(delete_account, user.id)
    return Response(status_code=202)
