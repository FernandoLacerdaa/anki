import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.db.models import Concept, ConnectionOpportunity
from app.dependencies import get_db
from app.pipeline.connection_discovery.pipeline import discover_connections
from app.schemas.connection_opportunity import ConnectionOpportunityResponse, DiscoveryRunResponse

router = APIRouter(prefix="/connections", tags=["connections"])


def _to_response(db: Session, opportunity: ConnectionOpportunity) -> ConnectionOpportunityResponse:
    concept_a = db.get(Concept, opportunity.concept_a_id)
    concept_b = db.get(Concept, opportunity.concept_b_id)
    return ConnectionOpportunityResponse(
        id=opportunity.id,
        concept_a_id=opportunity.concept_a_id,
        concept_a_name=concept_a.name if concept_a else "unknown",
        concept_b_id=opportunity.concept_b_id,
        concept_b_name=concept_b.name if concept_b else "unknown",
        connection_type=opportunity.connection_type,
        evidence=opportunity.evidence,
        confidence=opportunity.confidence,
        educational_value=opportunity.educational_value,
        transfer_potential=opportunity.transfer_potential,
        estimated_learning_gain=opportunity.estimated_learning_gain,
        suggested_teaching_angle=opportunity.suggested_teaching_angle,
        difficulty=opportunity.difficulty,
        status=opportunity.status,
        score_breakdown=json.loads(opportunity.score_breakdown),
        created_at=opportunity.created_at,
    )


@router.get("/discover", response_model=DiscoveryRunResponse)
async def discover(top_k: int = 5, db: Session = Depends(get_db)) -> DiscoveryRunResponse:
    """Runs the full Milestone3 pipeline and returns what it found. This exposes discovered
    *opportunities*, never generated lessons — the Teacher Agent's job remains untouched."""
    user = get_or_create_default_user(db)
    created, metrics = await discover_connections(db, user.id, top_k=top_k)
    return DiscoveryRunResponse(opportunities=[_to_response(db, o) for o in created], metrics=metrics)


@router.get("/pending", response_model=list[ConnectionOpportunityResponse])
async def list_pending(db: Session = Depends(get_db)) -> list[ConnectionOpportunityResponse]:
    opportunities = db.query(ConnectionOpportunity).filter(ConnectionOpportunity.status == "pending").all()
    return [_to_response(db, o) for o in opportunities]


@router.get("/{opportunity_id}", response_model=ConnectionOpportunityResponse)
async def get_opportunity(opportunity_id: str, db: Session = Depends(get_db)) -> ConnectionOpportunityResponse:
    opportunity = db.get(ConnectionOpportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Connection opportunity not found")
    return _to_response(db, opportunity)


@router.post("/{opportunity_id}/approve", response_model=ConnectionOpportunityResponse)
async def approve_opportunity(opportunity_id: str, db: Session = Depends(get_db)) -> ConnectionOpportunityResponse:
    opportunity = db.get(ConnectionOpportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Connection opportunity not found")
    opportunity.status = "approved"
    db.commit()
    db.refresh(opportunity)
    return _to_response(db, opportunity)


@router.post("/{opportunity_id}/reject", response_model=ConnectionOpportunityResponse)
async def reject_opportunity(opportunity_id: str, db: Session = Depends(get_db)) -> ConnectionOpportunityResponse:
    opportunity = db.get(ConnectionOpportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Connection opportunity not found")
    opportunity.status = "rejected"
    db.commit()
    db.refresh(opportunity)
    return _to_response(db, opportunity)
