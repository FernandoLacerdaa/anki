from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.db.models import Concept, ExpansionOpportunity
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
async def run(db: Session = Depends(get_db)) -> ExpansionRunResponse:
    """Runs a Knowledge Expansion pass (FEATURES.md): for the student's most central concepts that
    still have unexplored angles, asks an expert LLM what surrounding knowledge a great professor
    would add beyond the notes. Produces *opportunities*, never lessons — the Teacher Agent turns
    these into content when it teaches the concept."""
    user = get_or_create_default_user(db)
    created, metrics = await run_knowledge_expansion(db, user.id)
    return ExpansionRunResponse(opportunities=[_to_response(db, o) for o in created], metrics=metrics)


@router.post("/concepts/{concept_id}", response_model=list[ExpansionOpportunityResponse], status_code=201)
async def expand_one(concept_id: str, db: Session = Depends(get_db)) -> list[ExpansionOpportunityResponse]:
    """Expands a single named concept on demand — e.g. when the student lingers on it."""
    concept = db.get(Concept, concept_id)
    if concept is None:
        raise HTTPException(status_code=404, detail="Concept not found")
    created = await expand_concept(db, concept)
    db.commit()
    for opportunity in created:
        db.refresh(opportunity)
    return [_to_response(db, o) for o in created]


@router.get("/pending", response_model=list[ExpansionOpportunityResponse])
async def list_pending(db: Session = Depends(get_db)) -> list[ExpansionOpportunityResponse]:
    opportunities = (
        db.query(ExpansionOpportunity)
        .filter(ExpansionOpportunity.status == "pending")
        .order_by(ExpansionOpportunity.educational_value.desc())
        .all()
    )
    return [_to_response(db, o) for o in opportunities]


@router.get("/concepts/{concept_id}", response_model=list[ExpansionOpportunityResponse])
async def list_for_concept(concept_id: str, db: Session = Depends(get_db)) -> list[ExpansionOpportunityResponse]:
    opportunities = (
        db.query(ExpansionOpportunity)
        .filter(ExpansionOpportunity.concept_id == concept_id)
        .order_by(ExpansionOpportunity.educational_value.desc())
        .all()
    )
    return [_to_response(db, o) for o in opportunities]


@router.get("/{expansion_id}", response_model=ExpansionOpportunityResponse)
async def get_expansion(expansion_id: str, db: Session = Depends(get_db)) -> ExpansionOpportunityResponse:
    opportunity = db.get(ExpansionOpportunity, expansion_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Expansion opportunity not found")
    return _to_response(db, opportunity)


@router.post("/{expansion_id}/reject", response_model=ExpansionOpportunityResponse)
async def reject_expansion(expansion_id: str, db: Session = Depends(get_db)) -> ExpansionOpportunityResponse:
    opportunity = db.get(ExpansionOpportunity, expansion_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Expansion opportunity not found")
    opportunity.status = "rejected"
    db.commit()
    db.refresh(opportunity)
    return _to_response(db, opportunity)
