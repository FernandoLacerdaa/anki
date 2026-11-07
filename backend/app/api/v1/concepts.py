from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.accounts.deps import get_current_user
from app.accounts.ownership import owned_space
from app.db.models import Concept, ConceptEdge, User
from app.dependencies import get_db
from app.schemas.concept import ConceptResponse, RelatedConceptEdge

router = APIRouter(prefix="/documents", tags=["concepts"])


@router.get("/{document_id}/concepts", response_model=list[ConceptResponse])
async def list_document_concepts(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ConceptResponse]:
    owned_space(db, document_id, user, include_deleted=True)
    concepts = db.query(Concept).filter(Concept.document_id == document_id).all()
    concept_ids = [c.id for c in concepts]

    edges = (
        db.query(ConceptEdge)
        .filter(or_(ConceptEdge.from_concept_id.in_(concept_ids), ConceptEdge.to_concept_id.in_(concept_ids)))
        .all()
        if concept_ids
        else []
    )

    responses = []
    for concept in concepts:
        related = []
        for edge in edges:
            if edge.from_concept_id == concept.id:
                other = db.get(Concept, edge.to_concept_id)
                if other:
                    related.append(
                        RelatedConceptEdge(
                            concept_id=other.id, concept_name=other.name, relation_type=edge.relation_type, direction="outgoing"
                        )
                    )
            elif edge.to_concept_id == concept.id:
                other = db.get(Concept, edge.from_concept_id)
                if other:
                    related.append(
                        RelatedConceptEdge(
                            concept_id=other.id, concept_name=other.name, relation_type=edge.relation_type, direction="incoming"
                        )
                    )
        responses.append(
            ConceptResponse(
                id=concept.id,
                name=concept.name,
                summary=concept.summary,
                status=concept.status,
                created_at=concept.created_at,
                related=related,
            )
        )
    return responses
