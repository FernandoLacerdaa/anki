"""The Knowledge Expansion Engine (FEATURES.md).

Continuously asks, for concepts the student is learning:

    "What valuable knowledge surrounding this topic would an outstanding professor naturally teach
     that is NOT explicitly written in these notes?"

This replaces the Connection Discovery Engine's role in the continuous loop. The contrast is the
design, not an accident of it:

* Connection discovery generated cross-document concept *pairs* and searched for overlap between
  them. Its educational value came from coincidental similarity between separate PDFs, which
  degrades as more documents pile up.
* Expansion takes ONE concept from the current material and asks the LLM for the surrounding
  expertise a professor would add. The document is the context; the model is the expert. No other
  document is consulted — "otherwise ignore previous documents completely" (FEATURES.md).

What stays deterministic: which concepts get expanded (highest graph degree first — what the
material is most about), deduplication against existing expansions, and the stable ordering of
results. What is legitimately the LLM's to decide: the surrounding knowledge itself. FEATURES.md
is explicit that the expertise should come from the model, so — unlike connection discovery, where
the LLM only validated a deterministic search — here it genuinely proposes. The engine's job is to
bound, deduplicate, filter, and rank that expertise, not to pretend it invented it.
"""

import structlog
from sqlalchemy.orm import Session

from app.core.concurrency import map_bounded
from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.observability import timed_stage
from app.core.retry import retry_async
from app.db.models import Concept, ConceptEdge, ExpansionOpportunity
from app.pipeline.extraction.schemas import MATHEMATICAL_NODE_TYPES
from app.pipeline.generation.teacher_agent import rank_concepts_by_degree
from app.pipeline.knowledge_expansion.types import EXPANSION_TYPES, ExpansionCandidate, ExpansionResult

logger = structlog.get_logger()

DEFAULT_CONCEPTS_PER_RUN = 3  # how many concepts to expand per scheduler tick
DEFAULT_EXPANSIONS_PER_CONCEPT = 4  # how many candidates to ask the LLM for per concept
MIN_EDUCATIONAL_VALUE = 0.5  # below this the LLM itself doesn't rate the expansion worth surfacing

_SYSTEM_PROMPT = f"""You are an outstanding university professor with deep expertise across
mathematics, computer science, and the sciences. A student is studying a specific concept from
their course notes. Your task is NOT to summarize or restate those notes — the student already has
them. Your task is to teach the surrounding knowledge an exceptional professor would naturally add:
the things that are true and important about this concept but are almost never written in an
introductory treatment.

For the given concept, propose the most educationally valuable expansions — knowledge that goes
BEYOND the notes. Draw on your own expertise. Do NOT reference other documents or other courses;
work only from this concept and what you know about the subject.

Each expansion has a type, from: {", ".join(EXPANSION_TYPES)}.

Prioritise, in roughly this order when they apply:
- the hidden intuition that makes the idea feel inevitable rather than arbitrary
- the mathematical motivation for why an object has the exact form it has
- a derivation, a small illuminating proof idea, or a representative worked example
- the hidden assumptions the result quietly rests on, and the failure modes when they break
- geometric, probabilistic, optimization, or computational reinterpretations
- genuinely surprising consequences, and connections to deeper abstractions

Hard requirements for every expansion:
- It must teach something NOT obvious from the notes. If it merely restates the material, set
  already_in_notes to true and it will be discarded.
- It must be SPECIFIC to this concept. If your text could apply to dozens of unrelated concepts,
  it is too generic — rewrite it or omit it.
- It must be technically correct.
- Prefer one powerful idea stated precisely over five shallow observations.
- If no genuinely interesting conceptual insight exists, prefer deriving a formula, exposing an
  assumption, proving a small identity, or giving a representative example — these are almost
  always more valuable than generic commentary.

`insight` is the teaching itself — say the actual thing, not a description of what could be said.
`educational_value` is your honest 0..1 estimate of how much this deepens understanding."""

_MATH_HINT = (
    "\n\nThis concept is mathematical. Treat its notation as first-class: motivate the structure of "
    "the formula, derive it where a derivation illuminates, expose the assumptions it requires, and "
    "give its geometric or probabilistic reading. Reason about the mathematics, do not gesture at it."
)


def _concept_context(db: Session, concept: Concept) -> str:
    lines = [
        f"Concept: {concept.name}",
        f"Type: {concept.node_type}",
        f"What the notes say: {concept.summary or '(no summary captured)'}",
    ]
    if concept.latex:
        lines.append(f"Notation from the notes: {concept.latex}")

    edges = (
        db.query(ConceptEdge)
        .filter((ConceptEdge.from_concept_id == concept.id) | (ConceptEdge.to_concept_id == concept.id))
        .all()
    )
    neighbours = []
    for edge in edges:
        other_id = edge.to_concept_id if edge.from_concept_id == concept.id else edge.from_concept_id
        other = db.get(Concept, other_id)
        if other:
            neighbours.append(f"{other.name} ({edge.relation_type})")
    if neighbours:
        lines.append("Related concepts already in the notes: " + ", ".join(neighbours))
    return "\n".join(lines)


@retry_async(attempts=3)
async def _propose_expansions(db: Session, concept: Concept, limit: int) -> list[ExpansionCandidate]:
    system = _SYSTEM_PROMPT + (_MATH_HINT if concept.node_type in MATHEMATICAL_NODE_TYPES else "")
    user_message = (
        _concept_context(db, concept)
        + f"\n\nPropose up to {limit} expansions, best first. Return only genuinely valuable ones — "
        "fewer excellent expansions beat many mediocre ones."
    )
    request = GenerationRequest(system=system, messages=[{"role": "user", "content": user_message}], max_tokens=2048)
    raw = await get_llm_client().generate_structured(request, EXPANSION_JSON_SCHEMA)
    return ExpansionResult.model_validate(raw).expansions


def _existing_types_for_concept(db: Session, concept_id: str) -> set[str]:
    rows = db.query(ExpansionOpportunity.expansion_type).filter(ExpansionOpportunity.concept_id == concept_id).all()
    return {expansion_type for (expansion_type,) in rows}


async def expand_concept(db: Session, concept: Concept, limit: int = DEFAULT_EXPANSIONS_PER_CONCEPT) -> list[ExpansionOpportunity]:
    """Generates and persists new expansion opportunities for one concept. Deduplicates against
    expansions this concept already has (one per type), and drops anything the LLM flags as already
    in the notes or rates below the value floor. Caller commits."""
    candidates = await _propose_expansions(db, concept, limit)
    return persist_expansions(db, concept, candidates)


def persist_expansions(
    db: Session, concept: Concept, candidates: list[ExpansionCandidate]
) -> list[ExpansionOpportunity]:
    """The synchronous half of `expand_concept`, split out so a batch of concepts can have their
    proposals generated concurrently and then be written one at a time. Writes must not interleave
    with each other: dedup here is against rows this same batch may have just added, and the
    Session is not safe to mutate from several coroutines at once."""
    existing_types = _existing_types_for_concept(db, concept.id)

    created: list[ExpansionOpportunity] = []
    seen_this_run: set[str] = set()
    for candidate in candidates:
        if candidate.already_in_notes:
            continue
        if candidate.educational_value < MIN_EDUCATIONAL_VALUE:
            continue
        if candidate.expansion_type in existing_types or candidate.expansion_type in seen_this_run:
            continue  # one expansion per (concept, type); re-runs enrich, never duplicate

        opportunity = ExpansionOpportunity(
            concept_id=concept.id,
            expansion_type=candidate.expansion_type,
            title=candidate.title,
            insight=candidate.insight,
            teaching_angle=candidate.teaching_angle,
            educational_value=candidate.educational_value,
            difficulty=candidate.difficulty,
            status="pending",
        )
        db.add(opportunity)
        created.append(opportunity)
        seen_this_run.add(candidate.expansion_type)
        logger.info(
            "expansion.created",
            concept_id=concept.id,
            concept_name=concept.name,
            expansion_type=candidate.expansion_type,
            educational_value=candidate.educational_value,
        )
    return created


async def run_knowledge_expansion(
    db: Session,
    user_id: str,
    study_space_id: str,
    concepts_per_run: int = DEFAULT_CONCEPTS_PER_RUN,
    expansions_per_concept: int = DEFAULT_EXPANSIONS_PER_CONCEPT,
) -> tuple[list[ExpansionOpportunity], dict[str, int]]:
    """One expansion pass over ONE Study Space: pick its most central concepts that still have
    unexplored angles and expand them. Returns the newly created opportunities and per-stage
    metrics.

    `study_space_id` is required, not optional. This pass used to select from every concept the
    user owned, which meant a Probability upload could spend its expansion budget deepening Linear
    Algebra — the exact cross-subject bleed NEW_STRUCTURE.MD removes. A Study Space is a coherent
    learning world; enrichment for one must never be drawn from another.

    Concept selection is deterministic (highest graph degree first — what this space's material is
    most about), and prefers concepts with the fewest existing expansions so coverage spreads
    rather than piling every angle onto one concept."""
    metrics: dict[str, int] = {}

    with timed_stage("expansion_concept_selection", user_id=user_id, study_space_id=study_space_id) as log:
        concepts = (
            db.query(Concept)
            .filter(
                Concept.user_id == user_id,
                Concept.document_id == study_space_id,
                Concept.status == "active",
            )
            .all()
        )
        if not concepts:
            log.info("metric", concepts_available=0)
            return [], {"concepts_available": 0, "concepts_expanded": 0, "expansions_created": 0}

        ranked = rank_concepts_by_degree(db, [c.id for c in concepts])
        # Prefer concepts with the fewest existing expansions, breaking ties by graph centrality
        # (the rank order). A concept already fully expanded yields nothing new, so skip to ones
        # that still have room.
        rank_index = {concept.id: index for index, concept in enumerate(ranked)}
        counts = _expansion_counts(db, [c.id for c in ranked])
        ordered = sorted(ranked, key=lambda c: (counts.get(c.id, 0), rank_index[c.id]))
        targets = [c for c in ordered if counts.get(c.id, 0) < len(EXPANSION_TYPES)][:concepts_per_run]
        metrics["concepts_available"] = len(concepts)
        metrics["concepts_expanded"] = len(targets)
        log.info("metric", **metrics)

    created: list[ExpansionOpportunity] = []
    with timed_stage("expansion_generation", user_id=user_id, study_space_id=study_space_id) as log:
        # One proposal call per concept, and the concepts are independent — so ask for all of
        # them at once (bounded) instead of paying for each round-trip in series. Persisting
        # stays sequential; see persist_expansions.
        proposals = await map_bounded(
            targets, lambda concept: _propose_expansions(db, concept, expansions_per_concept)
        )
        for concept, candidates in zip(targets, proposals):
            if isinstance(candidates, Exception):
                log.error("expansion.concept_failed", concept_id=concept.id, error=str(candidates))
                continue
            created.extend(persist_expansions(db, concept, candidates))
        db.commit()
        for opportunity in created:
            db.refresh(opportunity)
        metrics["expansions_created"] = len(created)
        log.info("metric", expansions_created=len(created))

    return created, metrics


def _expansion_counts(db: Session, concept_ids: list[str]) -> dict[str, int]:
    if not concept_ids:
        return {}
    rows = (
        db.query(ExpansionOpportunity.concept_id)
        .filter(ExpansionOpportunity.concept_id.in_(concept_ids))
        .all()
    )
    counts: dict[str, int] = {}
    for (concept_id,) in rows:
        counts[concept_id] = counts.get(concept_id, 0) + 1
    return counts


# Structured-output schema for the LLM call. Defined after the module so the prompt above can read
# naturally; kept here rather than in types.py because it is an LLM-transport detail, not a domain
# type. additionalProperties:false and every field required, per OpenAI strict structured outputs.
EXPANSION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "expansions": {
            "type": "array",
            "minItems": 0,
            "items": {
                "type": "object",
                "properties": {
                    "expansion_type": {"type": "string", "enum": EXPANSION_TYPES},
                    "title": {"type": "string", "description": "A short, specific title for this expansion"},
                    "insight": {
                        "type": "string",
                        "description": "The actual knowledge — the thing the professor would say, stated specifically, not a description of it.",
                    },
                    "teaching_angle": {
                        "type": "string",
                        "description": "How to introduce this to a student who understands the base concept.",
                    },
                    "educational_value": {"type": "number", "description": "0..1 estimate of how much this deepens understanding"},
                    "difficulty": {"type": "string", "enum": ["beginner", "intermediate", "advanced"]},
                    "already_in_notes": {
                        "type": "boolean",
                        "description": "True if this is actually already stated in the notes (it will then be discarded — expansions must add what is NOT written).",
                    },
                },
                "required": [
                    "expansion_type",
                    "title",
                    "insight",
                    "teaching_angle",
                    "educational_value",
                    "difficulty",
                    "already_in_notes",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["expansions"],
    "additionalProperties": False,
}
