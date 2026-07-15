from pydantic import BaseModel

# FINAL_STEP_PRODUCT_EXPERIENCE.md Part 1's building-block palette, extended with the blocks a
# mathematical micro-lesson actually needs (OPUS.md Task 6). The Teacher Agent chooses a subset
# per response — never a fixed template — so this stays a flat, open palette rather than a
# per-content-type hardcoded mapping.
#
# The math blocks are what make a derivation expressible as a *derivation*: before they existed,
# a derivation had to be flattened into prose "content", which is precisely the flattening this
# iteration set out to remove from the pipeline.
TEACHING_BLOCK_TYPES = [
    # Prose blocks (unchanged — Step 3 / FINAL_STEP contract).
    "definition",
    "intuition",
    "analogy",
    "visualization",
    "hidden_assumptions",
    "counterexample",
    "misconception",
    "historical_motivation",
    "real_world_application",
    "industry_example",
    "programming_implementation",
    "research_implication",
    "interview_relevance",
    "challenge_question",
    "reflection",
    "next_concept",
    # Mathematical blocks.
    "formula",  # a statement of notation, on its own
    "derivation_step",  # one step of a derivation, with its justification
    "proof_step",  # one move in a proof sketch
    "worked_example_step",  # one step of a concrete computation
    "geometric_picture",  # the spatial reading of an expression
    "complexity",  # cost of an algorithm/procedure
]

GROUNDING_LEVELS = ["grounded", "inferred", "general_knowledge"]

TEACHING_RESPONSE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string", "description": "<=20 words, readable on a watch card in under 20 seconds"},
        "blocks": {
            "type": "array",
            "minItems": 2,
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {
                    "block_type": {"type": "string", "enum": TEACHING_BLOCK_TYPES},
                    "content": {"type": "string"},
                    "latex": {
                        "type": ["string", "null"],
                        "description": "The display notation for this block, in LaTeX, when the block IS a piece of mathematics (a formula, a derivation step, a proof step). null for prose blocks. Never duplicate the prose into this field — it is the equation, not a restatement.",
                    },
                },
                "required": ["block_type", "content", "latex"],
                "additionalProperties": False,
            },
        },
        "grounding": {"type": "string", "enum": GROUNDING_LEVELS},
    },
    "required": ["headline", "blocks", "grounding"],
    "additionalProperties": False,
}


class TeachingBlock(BaseModel):
    block_type: str
    content: str
    latex: str | None = None


class TeachingResponse(BaseModel):
    concept_id: str
    content_type: str
    headline: str
    blocks: list[TeachingBlock]
    grounding: str
    # The strategy this response was generated under. Persisted on the ContentItem so the next
    # selection can deliberately differ from it (strategy_selector.py).
    strategy: str | None = None
