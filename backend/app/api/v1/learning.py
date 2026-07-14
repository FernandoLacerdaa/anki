from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.dependencies import get_db
from app.pipeline.orchestrator.explanation import Explanation, build_explanation
from app.pipeline.orchestrator.orchestrator import OrchestratorDecision, rank_candidates, select_next
from app.pipeline.orchestrator.scoring import ScoreBreakdown

router = APIRouter(prefix="/learning", tags=["learning"])


@router.get("/next", response_model=OrchestratorDecision)
async def get_next(db: Session = Depends(get_db)) -> OrchestratorDecision:
    """Step4 Milestone2: decides WHAT to teach next. Never generates content — the Teacher
    Agent (Step2/3) remains solely responsible for that, out of scope here."""
    user = get_or_create_default_user(db)
    decision = select_next(db, user.id)
    if decision is None:
        raise HTTPException(status_code=404, detail="No eligible candidates right now")
    return decision


@router.get("/candidates", response_model=list[ScoreBreakdown])
async def get_candidates(db: Session = Depends(get_db)) -> list[ScoreBreakdown]:
    """Full ranked candidate list with per-component score breakdowns — for transparency and
    debugging, not just the single winner `/next` returns."""
    user = get_or_create_default_user(db)
    return rank_candidates(db, user.id)


@router.get("/explanation", response_model=Explanation)
async def get_explanation(
    concept_id: str = Query(...), content_type: str = Query(...), db: Session = Depends(get_db)
) -> Explanation:
    """Re-explains a specific (concept, content_type) candidate — not necessarily the current
    winner. Only works for candidates that are currently eligible (see candidates.py's
    eligibility gates); an ineligible combination has no score to explain."""
    user = get_or_create_default_user(db)
    ranked = rank_candidates(db, user.id)
    match = next(
        (b for b in ranked if b.candidate.concept_id == concept_id and b.candidate.content_type == content_type), None
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Not an eligible candidate right now")
    return build_explanation(match)
