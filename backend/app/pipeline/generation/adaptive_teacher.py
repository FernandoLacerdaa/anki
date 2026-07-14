import structlog
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.retry import retry_async
from app.db.models import Concept, ConceptEdge, ConnectionOpportunity, ReviewLog, ReviewState
from app.pipeline.generation.schemas import TEACHING_BLOCK_TYPES, TEACHING_RESPONSE_JSON_SCHEMA, TeachingResponse
from app.pipeline.orchestrator.orchestrator import OrchestratorDecision

logger = structlog.get_logger()

_SYSTEM_PROMPT = f"""You are an extraordinary university professor — not ChatGPT, not a
summarizer. You never simply explain; you teach. Every response should maximize insight,
understanding, connection, curiosity, transfer, mental models, and intuition.

You have a palette of building blocks: {", ".join(TEACHING_BLOCK_TYPES)}.

Choose 2 to 5 of them — whichever combination best teaches THIS concept to THIS student right
now, given everything you're told about their current understanding. Never use the same
combination out of habit. Concretely:
- Only include "misconception" if the student actually has an unresolved misconception on this
  concept — don't invent one.
- Only include "challenge_question" if the student's knowledge state shows they're ready for it
  (connected/mastered) — a challenge aimed at someone who just saw this for the first time
  teaches nothing but frustration.
- If a genuine cross-document connection is available, strongly consider including it (as
  "next_concept" or woven into "intuition") — a surprising connection is one of the most
  valuable things you can teach.
- "reflection" and "next_concept" are good closers when the student has been making steady
  progress; they're a poor fit for a student's very first exposure to a concept.
- Keep the headline readable in under 20 seconds; keep each block content concise — this may be
  read on a watch."""


def _related_concepts_context(db: Session, concept: Concept) -> list[str]:
    edges = (
        db.query(ConceptEdge)
        .filter(or_(ConceptEdge.from_concept_id == concept.id, ConceptEdge.to_concept_id == concept.id))
        .all()
    )
    context = []
    for edge in edges:
        other_id = edge.to_concept_id if edge.from_concept_id == concept.id else edge.from_concept_id
        other = db.get(Concept, other_id)
        if other:
            context.append(f"{other.name} ({edge.relation_type})")
    return context


def _connection_opportunities_context(db: Session, concept_id: str) -> list[str]:
    opportunities = (
        db.query(ConnectionOpportunity)
        .filter(
            or_(ConnectionOpportunity.concept_a_id == concept_id, ConnectionOpportunity.concept_b_id == concept_id),
            ConnectionOpportunity.status.in_(["pending", "approved"]),
        )
        .all()
    )
    context = []
    for opportunity in opportunities:
        other_id = opportunity.concept_b_id if opportunity.concept_a_id == concept_id else opportunity.concept_a_id
        other = db.get(Concept, other_id)
        if other:
            context.append(f"{other.name}: {opportunity.evidence} (teaching angle: {opportunity.suggested_teaching_angle})")
    return context


def _recent_review_history_context(db: Session, user_id: str, concept_id: str, limit: int = 5) -> list[str]:
    logs = (
        db.query(ReviewLog)
        .filter(ReviewLog.user_id == user_id, ReviewLog.concept_id == concept_id)
        .order_by(ReviewLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [f"{log.response_type}" for log in reversed(logs)]


def _student_model_context(review_state: ReviewState | None) -> str:
    if review_state is None:
        return "This student has never encountered this concept before (knowledge_state=unknown)."
    return (
        f"knowledge_state={review_state.knowledge_state}, mastery={review_state.mastery:.2f}, "
        f"mental_model_maturity={review_state.mental_model_maturity:.2f}, "
        f"transfer_ability={review_state.transfer_ability:.2f}, "
        f"misconception_pressure={review_state.misconception_pressure}, "
        f"confidence={review_state.confidence:.2f}"
    )


def _orchestrator_context(decision: OrchestratorDecision | None) -> str:
    if decision is None:
        return "No orchestrator decision context supplied."
    top_factors = ", ".join(f.label for f in decision.explanation.top_factors)
    return f"Selected because: {top_factors}. (source: {decision.score.candidate.source})"


@retry_async(attempts=3)
async def generate_teaching_response(
    db: Session,
    user_id: str,
    concept_id: str,
    content_type: str,
    decision: OrchestratorDecision | None = None,
) -> TeachingResponse:
    """The adaptive, multi-block Teacher Agent (FINAL_STEP Part 1) — consumes the knowledge
    graph, student model, orchestrator decision, connection opportunities, and review history,
    and produces a schema-validated response, never free-form text. This is additive: Step3's
    `teacher_agent.generate_and_persist_insight` (single-insight, ingestion-time) is untouched —
    this is the richer generator the continuous learning loop (Part 5) calls per notification."""
    concept = db.get(Concept, concept_id)
    if concept is None:
        raise ValueError(f"Unknown concept_id: {concept_id}")

    review_state = db.query(ReviewState).filter(ReviewState.user_id == user_id, ReviewState.concept_id == concept_id).first()
    related = _related_concepts_context(db, concept)
    connections = _connection_opportunities_context(db, concept_id)
    history = _recent_review_history_context(db, user_id, concept_id)

    context_lines = [
        f"Concept: {concept.name}",
        f"Summary: {concept.summary or 'N/A'}",
        f"Requested content_type (from the Learning Orchestrator): {content_type}",
        f"Student model: {_student_model_context(review_state)}",
        f"Orchestrator context: {_orchestrator_context(decision)}",
        f"Related concepts: {', '.join(related) if related else 'none yet'}",
        f"Discovered cross-document connections: {'; '.join(connections) if connections else 'none yet'}",
        f"Recent responses on this concept (oldest to newest): {', '.join(history) if history else 'none — first exposure'}",
    ]
    user_message = "\n".join(context_lines) + "\n\nTeach this concept to this student right now."

    request = GenerationRequest(system=_SYSTEM_PROMPT, messages=[{"role": "user", "content": user_message}], max_tokens=2048)
    raw = await get_llm_client().generate_structured(request, TEACHING_RESPONSE_JSON_SCHEMA)

    response = TeachingResponse(
        concept_id=concept_id,
        content_type=content_type,
        headline=raw["headline"],
        blocks=raw["blocks"],
        grounding=raw["grounding"],
    )
    logger.info(
        "adaptive_teacher.generated",
        concept_id=concept_id,
        content_type=content_type,
        block_types=[b.block_type for b in response.blocks],
    )
    return response
