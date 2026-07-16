import structlog
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.retry import retry_async
from app.db.models import Concept, ConceptEdge, ExpansionOpportunity, ReviewLog, ReviewState
from app.pipeline.extraction.schemas import MATHEMATICAL_NODE_TYPES
from app.pipeline.generation.schemas import TEACHING_BLOCK_TYPES, TEACHING_RESPONSE_JSON_SCHEMA, TeachingResponse
from app.pipeline.generation.strategy_selector import StrategySelection, select_strategy
from app.pipeline.orchestrator.orchestrator import OrchestratorDecision

logger = structlog.get_logger()

_SYSTEM_PROMPT = f"""You are an extraordinary university professor — not ChatGPT, not a
summarizer. You never simply explain; you teach. Every response should maximize insight,
understanding, connection, curiosity, transfer, mental models, and intuition.

A TEACHING STRATEGY has already been chosen for you (below). It is not a suggestion — it is the
decision about HOW this concept is being taught right now, made deliberately so that this
explanation differs from the ones the student has already seen. Execute that strategy. Do not
silently substitute an easier one: if you are asked for a derivation, derive; if you are asked
for a hidden assumption, do not give an intuition with an assumption mentioned at the end.

Express the strategy through 2 to 5 blocks from this palette: {", ".join(TEACHING_BLOCK_TYPES)}.
Choose the blocks that the strategy actually needs — a derivation is a sequence of
`derivation_step`s, a proof sketch is `proof_step`s, a worked example is `worked_example_step`s.
Never reach for the same block combination out of habit.

Assume the student is intelligent and already has the source material. Teach only what adds
genuine value. Never restate a definition unless the strategy IS a definition. If your response
could fit almost any concept, it is too generic and you have failed.

## Mathematics

When the concept is mathematical, the mathematics is the content — not decoration on prose.
- Put the actual notation in each block's `latex` field, as LaTeX. Prose blocks leave it null.
- Never put a restatement of the prose into `latex`. It is the equation, not a caption.
- Keep the prose `content` free of LaTeX commands, $-delimiters, and markdown (** or `): this is
  displayed on a watch with no renderer. In prose, name symbols in words or plain Unicode
  ("σ²", "the gradient of J") — ALL formal notation belongs in the `latex` field.
- A derivation step must be a real step: state what is done and why it is allowed. "We then
  simplify" is not a step.
- Explain WHY the expression has the structure it has. A student who can only restate a formula
  has learned nothing from you.

## Length

Keep the headline readable in under 20 seconds. Keep each block tight — this is read on a watch.
Depth over breadth: one idea, fully understood, beats five gestured at."""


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
            direction = "->" if edge.from_concept_id == concept.id else "<-"
            context.append(f"{other.name} [{other.node_type}] ({direction} {edge.relation_type})")
    return context


def _expansion_context(db: Session, concept_id: str) -> list[str]:
    """Surrounding knowledge worth teaching about THIS concept, beyond the notes (FEATURES.md).

    This replaces the old cross-document connection context. The difference is the whole point of
    the refactor: instead of feeding the Teacher Agent "here is a concept from another PDF that
    happens to be similar", it feeds "here is the hidden assumption / geometric reading / failure
    mode of the concept you are teaching right now" — expertise about the current material, not
    an accidental overlap with previous material. Highest educational value first; not-yet-taught
    expansions preferred so the professor keeps adding new depth rather than repeating itself.
    """
    expansions = (
        db.query(ExpansionOpportunity)
        .filter(ExpansionOpportunity.concept_id == concept_id, ExpansionOpportunity.status == "pending")
        .order_by(ExpansionOpportunity.taught.asc(), ExpansionOpportunity.educational_value.desc())
        .limit(4)
        .all()
    )
    return [f"[{e.expansion_type}] {e.title}: {e.insight} (angle: {e.teaching_angle})" for e in expansions]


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


def _mathematical_context(concept: Concept) -> list[str]:
    """The notation itself, handed to the model verbatim.

    Without this, a Teacher Agent asked to derive a formula has only the formula's *name* and a
    prose summary to work from — so it reconstructs the equation from memory and derives whatever
    it reconstructed, which is how a system produces a fluent derivation of the wrong thing.
    """
    if concept.node_type not in MATHEMATICAL_NODE_TYPES and not concept.latex:
        return []
    lines = [f"This is a mathematical object of type: {concept.node_type}."]
    if concept.latex:
        lines.append(f"Its notation, exactly as the source states it:\n{concept.latex}")
    else:
        lines.append(
            "Its notation could not be transcribed from the source. Do NOT invent a formula and "
            "present it as the source's — teach what can be taught without asserting notation."
        )
    return lines


@retry_async(attempts=3)
async def _generate(system: str, user_message: str) -> dict:
    request = GenerationRequest(
        system=system,
        messages=[{"role": "user", "content": user_message}],
        max_tokens=2048,
    )
    return await get_llm_client().generate_structured(request, TEACHING_RESPONSE_JSON_SCHEMA)


async def generate_teaching_response(
    db: Session,
    user_id: str,
    concept_id: str,
    content_type: str,
    decision: OrchestratorDecision | None = None,
    exclude_strategies: set[str] | None = None,
    strategy: StrategySelection | None = None,
) -> TeachingResponse:
    """The adaptive, multi-block Teacher Agent — consumes the knowledge graph, student model,
    orchestrator decision, discovered connections, and review history, and produces a
    schema-validated response, never free-form text.

    Two-phase by design (OPUS.md Task 2): a strategy is chosen deterministically FIRST
    (`strategy_selector`), then content is generated to execute it. Callers may pass a strategy
    directly (the multi-opportunity generator does, to fill a document with deliberately
    different angles) or `exclude_strategies` to force a change of perspective (Skip does).
    """
    concept = db.get(Concept, concept_id)
    if concept is None:
        raise ValueError(f"Unknown concept_id: {concept_id}")

    selection = strategy or select_strategy(db, user_id, concept, exclude=exclude_strategies)

    review_state = db.query(ReviewState).filter(ReviewState.user_id == user_id, ReviewState.concept_id == concept_id).first()
    related = _related_concepts_context(db, concept)
    expansions = _expansion_context(db, concept_id)
    history = _recent_review_history_context(db, user_id, concept_id)

    context_lines = [
        f"Concept: {concept.name}",
        f"Node type: {concept.node_type}",
        f"Summary: {concept.summary or 'N/A'}",
        *_mathematical_context(concept),
        "",
        f"Requested content_type (from the Learning Orchestrator): {content_type}",
        f"Student model: {_student_model_context(review_state)}",
        f"Orchestrator context: {_orchestrator_context(decision)}",
        f"Related concepts in the graph: {', '.join(related) if related else 'none yet'}",
        "Surrounding knowledge a great professor would add (from the Knowledge Expansion Engine — "
        f"expertise about THIS concept, beyond the notes): {'; '.join(expansions) if expansions else 'none yet'}",
        f"Recent responses on this concept (oldest to newest): {', '.join(history) if history else 'none — first exposure'}",
    ]

    if selection is not None:
        context_lines += [
            "",
            f"## YOUR TEACHING STRATEGY: {selection.strategy}",
            selection.guidance,
        ]

    user_message = "\n".join(context_lines) + "\n\nTeach this concept to this student right now."

    raw = await _generate(_SYSTEM_PROMPT, user_message)

    response = TeachingResponse(
        concept_id=concept_id,
        content_type=content_type,
        headline=raw["headline"],
        blocks=raw["blocks"],
        grounding=raw["grounding"],
        strategy=selection.strategy if selection else None,
    )
    logger.info(
        "adaptive_teacher.generated",
        concept_id=concept_id,
        content_type=content_type,
        node_type=concept.node_type,
        strategy=response.strategy,
        block_types=[b.block_type for b in response.blocks],
    )
    return response
