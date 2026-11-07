from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.accounts.deps import get_current_user
from app.accounts.ownership import owned_concept
from app.db.models import ReviewState, User
from app.dependencies import get_db
from app.pipeline.student_model.service import record_review
from app.schemas.review import ReviewRequest, ReviewStateResponse

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewStateResponse, status_code=201)
async def submit_review(
    request: ReviewRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReviewState:
    owned_concept(db, request.concept_id, user)
    try:
        return record_review(
            db,
            user_id=user.id,
            concept_id=request.concept_id,
            content_item_id=request.content_item_id,
            response_type=request.response_type,
            response_time_ms=request.response_time_ms,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/state/{concept_id}", response_model=ReviewStateResponse)
async def get_review_state(
    concept_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReviewState:
    review_state = (
        db.query(ReviewState).filter(ReviewState.user_id == user.id, ReviewState.concept_id == concept_id).first()
    )
    if review_state is None:
        raise HTTPException(status_code=404, detail="No review state yet for this concept")
    return review_state
