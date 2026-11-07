from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.accounts import limits
from app.accounts.deps import get_current_user
from app.accounts.ownership import owned_concept, owned_expansion, owned_space
from app.db.models import Concept, ExpansionOpportunity, User
from app.dependencies import get_db
from app.pipeline.knowledge_expansion.engine import expand_concept, run_knowledge_expansion
from app.schemas.expansion import ExpansionOpportunityResponse, ExpansionRunResponse

router = APIRouter(prefix="/expansions", tags=["expansions"])


def _to_response(db: Session, opportunity: ExpansionOpportunity) -> ExpansionOpportunityResponse:
    concept = db.get(Concept, opportunity.concept_id)
    return ExpansionOpportunityResponse(
        id=opportunity.id,
        concept_id=opportunity.concept_id,
        concept_name=concept.name if concept else "unknown",
        expansion_type=opportunity.expansion_type,
        title=opportunity.title,
        insight=opportunity.insight,
        teaching_angle=opportunity.teaching_angle,
        educational_value=opportunity.educational_value,
        difficulty=opportunity.difficulty,
        status=opportunity.status,
        taught=opportunity.taught,
        created_at=opportunity.created_at,
    )


@router.post("/run", response_model=ExpansionRunResponse, status_code=201)
async def run(
    study_space_id: str = Query(..., description="The Study Space to deepen. Required — expansion never crosses subjects."),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExpansionRunResponse:
    """Runs a Knowledge Expansion pass (FEATURES.md) over ONE Study Space: for that space's most
    central concepts that still have unexplored angles, asks an expert LLM what surrounding
    knowledge a great professor would add beyond the notes. Produces *opportunities*, never
    lessons — the Teacher Agent turns these into content when it teaches the concept.

    The space is required (NEW_STRUCTURE.MD §15). This pass used to run over every concept the
    student owned, so one subject's upload could consume the whole budget deepening another."""
    owned_space(db, study_space_id, user)
    limits.charge(db, user, limits.LESSONS)
    created, metrics = await run_knowledge_expansion(db, user.id, study_space_id)
    return ExpansionRunResponse(opportunities=[_to_response(db, o) for o in created], metrics=metrics)


@router.post("/concepts/{concept_id}", response_model=list[ExpansionOpportunityResponse], status_code=201)
async def expand_one(
    concept_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ExpansionOpportunityResponse]:
    """Expands a single named concept on demand — e.g. when the student lingers on it."""
    concept = owned_concept(db, concept_id, user)
    limits.charge(db, user, limits.LESSONS)
    created = await expand_concept(db, concept)
    db.commit()
    for opportunity in created:
        db.refresh(opportunity)
    return [_to_response(db, o) for o in created]


@router.get("/pending", response_model=list[ExpansionOpportunityResponse])
async def list_pending(
    study_space_id: str = Query(..., description="Only this Study Space's pending expansions."),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ExpansionOpportunityResponse]:
    """Pending expansions for ONE Study Space.

    Required rather than optional: an unscoped listing is a cross-subject queue, which is the shape
    NEW_STRUCTURE.MD removes (§15 — a scoped request must never return another space's data).
    Expansions hang off concepts, so the scope is applied by joining through Concept."""
    owned_space(db, study_space_id, user)
    opportunities = (
        db.query(ExpansionOpportunity)
        .join(Concept, ExpansionOpportunity.concept_id == Concept.id)
        .filter(ExpansionOpportunity.status == "pending", Concept.document_id == study_space_id)
        .order_by(ExpansionOpportunity.educational_value.desc())
        .all()
    )
    return [_to_response(db, o) for o in opportunities]


@router.get("/concepts/{concept_id}", response_model=list[ExpansionOpportunityResponse])
async def list_for_concept(
    concept_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ExpansionOpportunityResponse]:
    owned_concept(db, concept_id, user)
    opportunities = (
        db.query(ExpansionOpportunity)
        .filter(ExpansionOpportunity.concept_id == concept_id)
        .order_by(ExpansionOpportunity.educational_value.desc())
        .all()
    )
    return [_to_response(db, o) for o in opportunities]


@router.get("/{expansion_id}", response_model=ExpansionOpportunityResponse)
async def get_expansion(
    expansion_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExpansionOpportunityResponse:
    opportunity = owned_expansion(db, expansion_id, user)
    return _to_response(db, opportunity)


@router.post("/{expansion_id}/reject", response_model=ExpansionOpportunityResponse)
async def reject_expansion(
    expansion_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExpansionOpportunityResponse:
    opportunity = owned_expansion(db, expansion_id, user)
    opportunity.status = "rejected"
    db.commit()
    db.refresh(opportunity)
    return _to_response(db, opportunity)
