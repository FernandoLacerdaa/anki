import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.accounts.deps import get_current_user
from app.accounts.ownership import owned_space
from app.db.models import Concept, ContentItem, NotificationQueueItem, User
from app.dependencies import get_db
from app.pipeline.generation.opportunities import OPPORTUNITY_CONTENT_TYPE
from app.pipeline.generation.strategies import get_strategy
from app.schemas.insight import InsightResponse, OpportunityResponse

router = APIRouter(prefix="/documents", tags=["insights"])


@router.get("/{document_id}/insights", response_model=list[InsightResponse])
async def list_document_insights(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[InsightResponse]:
    owned_space(db, document_id, user, include_deleted=True)
    concept_ids = [concept_id for (concept_id,) in db.query(Concept.id).filter(Concept.document_id == document_id).all()]
    if not concept_ids:
        return []

    items = (
        db.query(ContentItem)
        .filter(ContentItem.content_type == "insight", ContentItem.concept_id.in_(concept_ids))
        .all()
    )

    responses = []
    for item in items:
        payload = json.loads(item.payload)
        concept = db.get(Concept, item.concept_id)
        responses.append(
            InsightResponse(
                id=item.id,
                concept_id=item.concept_id,
                concept_name=concept.name if concept else "unknown",
                title=payload["title"],
                body=payload["body"],
                grounding=item.grounding,
                created_at=item.created_at,
            )
        )
    return responses


@router.get("/{document_id}/opportunities", response_model=list[OpportunityResponse])
async def list_document_opportunities(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[OpportunityResponse]:
    """Every teaching opportunity this document yielded (OPUS Task 3) — the pool the orchestrator
    selects from and Skip draws its next angle from, each tagged with the strategy behind it so
    the collection's diversity is inspectable rather than merely claimed."""
    owned_space(db, document_id, user, include_deleted=True)
    items = (
        db.query(ContentItem)
        .filter(ContentItem.document_id == document_id, ContentItem.content_type == OPPORTUNITY_CONTENT_TYPE)
        .order_by(ContentItem.created_at.asc(), ContentItem.id.asc())
        .all()
    )
    if not items:
        return []

    served_ids = {
        content_item_id
        for (content_item_id,) in db.query(NotificationQueueItem.content_item_id)
        .filter(NotificationQueueItem.content_item_id.in_([item.id for item in items]))
        .all()
    }

    responses = []
    for item in items:
        payload = json.loads(item.payload)
        concept = db.get(Concept, item.concept_id)
        strategy = get_strategy(item.strategy) if item.strategy else None
        responses.append(
            OpportunityResponse(
                id=item.id,
                concept_id=item.concept_id,
                concept_name=concept.name if concept else "unknown",
                node_type=concept.node_type if concept else "concept",
                strategy=item.strategy,
                family=strategy.family if strategy else None,
                headline=payload.get("headline", ""),
                blocks=payload.get("blocks", []),
                grounding=item.grounding,
                served=item.id in served_ids,
                created_at=item.created_at,
            )
        )
    return responses
