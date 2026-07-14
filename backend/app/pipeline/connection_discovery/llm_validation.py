from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.retry import retry_async
from app.pipeline.connection_discovery.types import (
    CONNECTION_TYPES,
    DIFFICULTY_LEVELS,
    ConnectionCandidatePair,
    ConnectionValidationResult,
)

_SYSTEM_PROMPT = f"""You are validating a candidate educational connection between two concepts
that a deterministic pipeline has already identified as structurally worth checking (moderate
embedding similarity, shared prerequisites, and/or graph distance — supplied below as evidence).

Your job is ONLY to judge and enrich, never to search: decide whether these two concepts share a
genuine, non-obvious connection worth teaching explicitly — not a superficial or coincidental
similarity. A genuine connection is something like "PCA and least squares both rely on
eigenvectors and projections" — a real shared structure, not just "both are math topics."

If genuine, classify it using ONE of these connection types: {", ".join(CONNECTION_TYPES)}.
Rate difficulty as one of: {", ".join(DIFFICULTY_LEVELS)}.

If the connection is superficial, coincidental, or not worth teaching, set is_genuine to false —
do not force a classification onto a weak pairing just because you were asked to evaluate it."""

VALIDATION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "is_genuine": {"type": "boolean"},
        "connection_type": {"type": "string", "enum": CONNECTION_TYPES},
        "evidence": {"type": "string", "description": "One or two sentences describing the actual shared structure"},
        "confidence": {"type": "number"},
        "suggested_teaching_angle": {
            "type": "string",
            "description": "How a teacher would introduce this connection to a student who understands both concepts individually",
        },
        "difficulty": {"type": "string", "enum": DIFFICULTY_LEVELS},
    },
    "required": ["is_genuine", "connection_type", "evidence", "confidence", "suggested_teaching_angle", "difficulty"],
    "additionalProperties": False,
}


@retry_async(attempts=3)
async def validate_connection(pair: ConnectionCandidatePair) -> ConnectionValidationResult:
    evidence_lines = [f"Embedding similarity: {pair.embedding_similarity:.2f}"]
    if pair.shared_prerequisite_ids:
        evidence_lines.append(f"Shared prerequisite concepts: {len(pair.shared_prerequisite_ids)}")
    if pair.graph_distance is not None:
        evidence_lines.append(f"Graph distance: {pair.graph_distance} hops")
    else:
        evidence_lines.append("Graph distance: no existing path between them")

    user_message = (
        f"Concept A: {pair.concept_a_name}\n"
        f"Concept B: {pair.concept_b_name}\n"
        f"Structural evidence:\n- " + "\n- ".join(evidence_lines)
    )

    request = GenerationRequest(system=_SYSTEM_PROMPT, messages=[{"role": "user", "content": user_message}], max_tokens=1024)
    raw = await get_llm_client().generate_structured(request, VALIDATION_JSON_SCHEMA)
    return ConnectionValidationResult.model_validate(raw)
