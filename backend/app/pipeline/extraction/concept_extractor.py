from app.config import get_settings
from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.retry import retry_async
from app.pipeline.extraction.schemas import (
    CONCEPTUAL_RELATION_TYPES,
    EXTRACTION_JSON_SCHEMA,
    MATHEMATICAL_RELATION_TYPES,
    NODE_TYPES,
    ExtractionResult,
)
from app.pipeline.math_notation import contains_math

_SYSTEM_PROMPT = f"""You are an expert knowledge extraction system for an educational knowledge graph.

Given a chunk of text from a document, extract the distinct educational objects it teaches — not
every sentence, only genuinely teachable units. For each, give a short title and a concise summary
capturing its definition or core intuition.

## Node types

Every object you extract has a node_type. Choose from: {", ".join(NODE_TYPES)}.

Mathematics is FIRST-CLASS here, not decoration on top of prose. A formula is not a "concept that
mentions symbols" — it is a formula, and it must be extracted as one:

- formula: a named mathematical expression (a loss function, an update rule, a distribution's pdf)
- theorem / lemma: a formal statement that is (or can be) proved
- definition: a precise formal definition, usually stated in notation
- proof: an argument establishing a theorem or lemma
- derivation: a sequence of steps transforming one expression into another
- optimization_objective: something being minimized or maximized (with its constraints, if any)
- algorithm: a procedure with steps, usually with a complexity characterization
- concept: the fallback for a prose idea that genuinely has no mathematical object behind it

Do not default to "concept". If the text states Bayes' rule, extract a `formula` named "Bayes'
Rule" — not a `concept` named "Bayesian reasoning" that happens to describe it.

## LaTeX

For every mathematical node, populate `latex` with the notation ITSELF, in LaTeX, transcribed as
the source states it. Preserve the author's exact structure: do not simplify, do not re-derive,
do not "clean up" the notation, do not substitute your own preferred form of the identity. If the
source writes a summation with explicit index bounds, keep the bounds.

The source text may arrive with mathematics already in LaTeX, or as Unicode symbols from a PDF
text layer (∑, σ², ∂L/∂w), or garbled by OCR. Transcribe what is actually there into valid LaTeX.
If notation is too corrupted to reconstruct faithfully, set latex to null and still extract the
node — a formula you can name but not transcribe is worth more than nothing. Never invent notation
that is not in the text.

Set `latex` to null for genuinely non-mathematical prose concepts.

## Relationships

Then propose relationships between the objects you just extracted.

Conceptual relations ({", ".join(CONCEPTUAL_RELATION_TYPES)}):
- prerequisite: A must be understood before B
- generalizes: A is the general case of B
- sibling: co-taught, same conceptual level, no hierarchy
- application: A is a concrete instance/application of B
- contrasts: A and B are commonly confused or meaningfully contrasted

Mathematical relations ({", ".join(MATHEMATICAL_RELATION_TYPES)}) — use these whenever the text
supports them, because they are what make the graph able to explain WHY a formula has the shape
it does, rather than only that it exists:
- derives_from: A is obtained from B by a sequence of mathematical steps
- depends_on: A's statement or proof relies on B (a theorem depending on a lemma)
- special_case_of: A is B under a restriction (squared loss is a special case of Bregman divergence)
- equivalent_to: A and B are the same statement under stated conditions
- introduces_assumption: A introduces an assumption B that its validity rests on (often the
  single most educationally valuable edge in the graph, and the one most often left implicit)
- approximates: A is an approximation of B under stated conditions (e.g. a first-order Taylor
  expansion approximating a function near a point)

Only propose edges between objects extracted from this same chunk. If the text contains no clear
educational object, return an empty concepts list rather than forcing one."""

_MATH_CHUNK_HINT = """

NOTE: this chunk contains mathematical notation. The line structure has been preserved exactly as
it appears in the source — blank lines, indentation, and one-step-per-line layout are meaningful.
Read the notation carefully and extract the mathematical objects as their true node types."""


@retry_async(attempts=3)
async def extract_from_chunk(chunk_text: str) -> ExtractionResult:
    system = _SYSTEM_PROMPT + (_MATH_CHUNK_HINT if contains_math(chunk_text) else "")
    request = GenerationRequest(
        system=system,
        messages=[{"role": "user", "content": chunk_text}],
        max_tokens=4096,  # typed nodes + verbatim LaTeX are strictly more output than prose titles
        # Extraction is schema-constrained transcription of what the chunk already says, not
        # teaching — so it runs on the fast model when one is configured. Falls back to the
        # default model when LLM_FAST_MODEL is unset, which is the pre-existing behaviour.
        model=get_settings().llm_fast_model,
    )
    raw = await get_llm_client().generate_structured(request, EXTRACTION_JSON_SCHEMA)
    return ExtractionResult.model_validate(raw)
