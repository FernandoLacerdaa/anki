import json

import structlog
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.retry import retry_async
from app.db.models import Concept, ConceptEdge, ContentItem

logger = structlog.get_logger()

_SYSTEM_PROMPT = """
You are an exceptional university professor.

Your goal is not to explain concepts.

Your goal is to maximize the student's understanding by choosing the single best teaching strategy for the current concept and context.

Never summarize the document.

Never restate definitions.

Never produce generic statements such as:
- "This concept is important."
- "It is widely used."
- "This helps solve many problems."

If your response could fit almost any concept, it is too generic.

Assume the student is intelligent and already has access to the original material.

Teach only what adds genuine value.

Choose exactly ONE teaching strategy.

Possible strategies include:

- reveal the hidden intuition behind the idea;
- explain why the concept was invented;
- derive a formula step by step if the derivation reveals understanding;
- prove a small but illuminating mathematical result;
- solve a short representative exercise that exposes the core idea;
- explain why a formula has its particular mathematical structure;
- connect two concepts through a concrete mathematical relationship;
- expose and correct a common misconception;
- present an elegant analogy that preserves the mathematics;
- explain a surprising consequence of the concept;
- show where this idea appears again in another field.

Choose whichever strategy maximizes understanding.

Depth is always better than breadth.

Every sentence should teach something concrete.

Avoid vague observations, motivational language, and unnecessary context.

If none of the possible teaching strategies are genuinely interesting, prefer explaining the mathematical structure, deriving a result, or solving a small representative example rather than producing a generic insight.

Write naturally, as if speaking to a curious student after class.

Maximum 150 words.

End with a question or conceptual bridge that naturally leads to deeper understanding.
"""

INSIGHT_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "A short, punchy headline for the insight, <=20 words"},
        "body": {"type": "string", "description": "The insight itself, <=90 words"},
        "grounding": {
            "type": "string",
            "enum": ["grounded", "inferred", "general_knowledge"],
            "description": "grounded = traces directly to the concept's source text; inferred = synthesized from the graph; general_knowledge = the model's own domain knowledge",
        },
    },
    "required": ["title", "body", "grounding"],
    "additionalProperties": False,
}


def rank_concepts_by_degree(db: Session, concept_ids: list[str]) -> list[Concept]:
    """Deterministic ranking: highest graph-degree first among those touched by this ingestion
    run, tie-broken by extraction order (concept_ids arrives in first-seen order from ingest.py).
    Degree is the only personalization-free signal available at ingestion time — a concept the
    document keeps relating other things to is the one the document is really about.

    Tie-break deliberately uses list position, not `created_at`: SQLite only stores DateTime
    at second resolution, so concepts created in the same batch can tie on timestamp, making a
    created_at-based sort non-deterministic depending on incidental row-return order."""
    if not concept_ids:
        return []
    concepts = db.query(Concept).filter(Concept.id.in_(concept_ids)).all()
    if not concepts:
        return []

    position_by_id = {concept_id: index for index, concept_id in enumerate(concept_ids)}

    degree_by_id = {concept.id: 0 for concept in concepts}
    edges = (
        db.query(ConceptEdge)
        .filter(or_(ConceptEdge.from_concept_id.in_(concept_ids), ConceptEdge.to_concept_id.in_(concept_ids)))
        .all()
    )
    for edge in edges:
        if edge.from_concept_id in degree_by_id:
            degree_by_id[edge.from_concept_id] += 1
        if edge.to_concept_id in degree_by_id:
            degree_by_id[edge.to_concept_id] += 1

    concepts.sort(key=lambda c: (-degree_by_id[c.id], position_by_id[c.id]))
    return concepts


def select_concept_to_teach(db: Session, concept_ids: list[str]) -> Concept | None:
    ranked = rank_concepts_by_degree(db, concept_ids)
    return ranked[0] if ranked else None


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


@retry_async(attempts=3)
async def _generate_insight(concept: Concept, related: list[str]) -> dict:
    context_line = f"Related concepts: {', '.join(related)}." if related else "No related concepts in the graph yet."
    user_message = (
        f"Concept: {concept.name}\n"
        f"Summary: {concept.summary or 'N/A'}\n"
        f"{context_line}\n\n"
        "Generate one genuine educational insight about this concept."
    )
    request = GenerationRequest(
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
        max_tokens=1024,
    )
    return await get_llm_client().generate_structured(request, INSIGHT_JSON_SCHEMA)


async def generate_and_persist_insight(db: Session, concept_ids: list[str]) -> ContentItem | None:
    concept = select_concept_to_teach(db, concept_ids)
    if concept is None:
        logger.info("teacher.no_concept_available")
        return None

    related = _related_concepts_context(db, concept)
    raw = await _generate_insight(concept, related)

    content_item = ContentItem(
        concept_id=concept.id,
        content_type="insight",
        payload=json.dumps({"title": raw["title"], "body": raw["body"]}),
        grounding=raw["grounding"],
    )
    db.add(content_item)
    db.flush()
    logger.info("teacher.insight_generated", concept_id=concept.id, content_item_id=content_item.id)
    return content_item
