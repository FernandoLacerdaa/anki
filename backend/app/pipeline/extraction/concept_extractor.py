from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.retry import retry_async
from app.pipeline.extraction.schemas import EXTRACTION_JSON_SCHEMA, RELATION_TYPES, ExtractionResult

_SYSTEM_PROMPT = f"""You are an expert knowledge extraction system for an educational knowledge graph.

Given a chunk of text from a document, extract the distinct educational concepts it teaches
(named ideas, theorems, formulas, procedures, definitions) — not every sentence, only genuinely
teachable units. For each, give a short title and a concise summary capturing its definition or
core intuition.

Then propose relationships between the concepts you just extracted, using ONLY these relation
types: {", ".join(RELATION_TYPES)}.
- prerequisite: A must be understood before B
- generalizes: A is the general case of B
- sibling: co-taught, same conceptual level, no hierarchy
- application: A is a concrete instance/application of B
- contrasts: A and B are commonly confused or meaningfully contrasted

Only propose edges between concepts extracted from this same chunk. If the text contains no
clear educational concept, return an empty concepts list rather than forcing one."""


@retry_async(attempts=3)
async def extract_from_chunk(chunk_text: str) -> ExtractionResult:
    request = GenerationRequest(
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": chunk_text}],
        max_tokens=2048,
    )
    raw = await get_llm_client().generate_structured(request, EXTRACTION_JSON_SCHEMA)
    return ExtractionResult.model_validate(raw)
