from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.default_user import get_or_create_default_user
from app.db.models import Concept, ConceptEdge, ConnectionOpportunity, ExpansionOpportunity, Misconception, ReviewState
from app.dependencies import get_db
from app.schemas.dashboard import (
    DashboardSummary,
    GraphEdge,
    GraphNode,
    GraphResponse,
    KnowledgeGap,
    RecentlyMasteredConcept,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

MASTERY_GAP_THRESHOLD = 0.5
MAX_KNOWLEDGE_GAPS = 10
MAX_RECENTLY_MASTERED = 10


@router.get("/graph", response_model=GraphResponse)
async def get_graph(db: Session = Depends(get_db)) -> GraphResponse:
    """The student's "mental map" (FINAL_STEP Part 6) — every concept and edge, with enough
    student-model state attached to color/size nodes by understanding, not just topology."""
    user = get_or_create_default_user(db)
    concepts = db.query(Concept).filter(Concept.user_id == user.id, Concept.status == "active").all()
    review_states = {rs.concept_id: rs for rs in db.query(ReviewState).filter(ReviewState.user_id == user.id).all()}
    concept_ids = [c.id for c in concepts]
    edges = (
        db.query(ConceptEdge)
        .filter(ConceptEdge.from_concept_id.in_(concept_ids), ConceptEdge.to_concept_id.in_(concept_ids))
        .all()
        if concept_ids
        else []
    )

    nodes = [
        GraphNode(
            id=c.id,
            name=c.name,
            knowledge_state=review_states[c.id].knowledge_state if c.id in review_states else "unknown",
            mastery=review_states[c.id].mastery if c.id in review_states else 0.0,
        )
        for c in concepts
    ]
    graph_edges = [GraphEdge(from_id=e.from_concept_id, to_id=e.to_concept_id, relation_type=e.relation_type) for e in edges]
    return GraphResponse(nodes=nodes, edges=graph_edges)


@router.get("/summary", response_model=DashboardSummary)
async def get_summary(db: Session = Depends(get_db)) -> DashboardSummary:
    """Deliberately not streaks/points (FINAL_STEP Part 6's explicit instruction) — mastery
    distribution, transfer/curiosity trends, misconceptions, discovered connections, and
    concrete knowledge gaps instead. Every field here is computed live from existing tables;
    nothing is a fabricated time series (real "evolution over time" needs Milestone7's
    learning_snapshots, not built yet — see README limitations)."""
    user = get_or_create_default_user(db)
    concepts = db.query(Concept).filter(Concept.user_id == user.id, Concept.status == "active").all()
    review_states = {rs.concept_id: rs for rs in db.query(ReviewState).filter(ReviewState.user_id == user.id).all()}

    concepts_by_state: dict[str, int] = {}
    for concept in concepts:
        state = review_states[concept.id].knowledge_state if concept.id in review_states else "unknown"
        concepts_by_state[state] = concepts_by_state.get(state, 0) + 1

    states_with_data = list(review_states.values())
    mastery_avg = sum(s.mastery for s in states_with_data) / len(states_with_data) if states_with_data else 0.0
    transfer_avg = sum(s.transfer_ability for s in states_with_data) / len(states_with_data) if states_with_data else 0.0
    curiosity_avg = sum(s.curiosity for s in states_with_data) / len(states_with_data) if states_with_data else 0.0

    misconceptions_open = (
        db.query(Misconception).filter(Misconception.user_id == user.id, Misconception.resolved_at.is_(None)).count()
    )
    misconceptions_resolved = (
        db.query(Misconception).filter(Misconception.user_id == user.id, Misconception.resolved_at.isnot(None)).count()
    )

    concept_ids = [c.id for c in concepts]
    # single-user MVP: every concept belongs to the same user, so every opportunity does too —
    # no ownership filter needed (unlike a real multi-user deployment, which would need one).
    all_opportunities = db.query(ConnectionOpportunity).all()
    connections_pending = sum(1 for o in all_opportunities if o.status == "pending")
    connections_approved = sum(1 for o in all_opportunities if o.status == "approved")

    all_expansions = db.query(ExpansionOpportunity).all()
    expansions_pending = sum(1 for e in all_expansions if e.status == "pending")

    concept_by_id = {c.id: c for c in concepts}
    prerequisite_edges = (
        db.query(ConceptEdge)
        .filter(ConceptEdge.relation_type == "prerequisite", ConceptEdge.to_concept_id.in_(concept_ids))
        .all()
        if concept_ids
        else []
    )
    knowledge_gaps = []
    for edge in prerequisite_edges:
        prereq_state = review_states.get(edge.from_concept_id)
        prereq_mastery = prereq_state.mastery if prereq_state else 0.0
        if prereq_mastery < MASTERY_GAP_THRESHOLD and edge.from_concept_id in concept_by_id and edge.to_concept_id in concept_by_id:
            knowledge_gaps.append(
                KnowledgeGap(
                    concept_name=concept_by_id[edge.to_concept_id].name,
                    prerequisite_name=concept_by_id[edge.from_concept_id].name,
                    prerequisite_mastery=prereq_mastery,
                )
            )
    knowledge_gaps.sort(key=lambda g: g.prerequisite_mastery)

    recently_mastered = [
        RecentlyMasteredConcept(concept_name=concept_by_id[rs.concept_id].name, mastery=rs.mastery)
        for rs in sorted(states_with_data, key=lambda s: s.updated_at, reverse=True)
        if rs.knowledge_state == "mastered" and rs.concept_id in concept_by_id
    ]

    return DashboardSummary(
        concepts_total=len(concepts),
        concepts_by_knowledge_state=concepts_by_state,
        mastery_avg=mastery_avg,
        transfer_ability_avg=transfer_avg,
        curiosity_avg=curiosity_avg,
        misconceptions_open=misconceptions_open,
        misconceptions_resolved=misconceptions_resolved,
        connections_discovered_total=len(all_opportunities),
        connections_pending=connections_pending,
        connections_approved=connections_approved,
        expansions_total=len(all_expansions),
        expansions_pending=expansions_pending,
        knowledge_gaps=knowledge_gaps[:MAX_KNOWLEDGE_GAPS],
        recently_mastered=recently_mastered[:MAX_RECENTLY_MASTERED],
    )
