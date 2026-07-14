from pydantic import BaseModel

# FINAL_STEP_PRODUCT_EXPERIENCE.md Part 1's full building-block palette. The Teacher Agent
# chooses a subset (2-5) per response — never a fixed template — so this is deliberately a flat,
# open palette rather than a per-content-type hardcoded mapping.
TEACHING_BLOCK_TYPES = [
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
                },
                "required": ["block_type", "content"],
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


class TeachingResponse(BaseModel):
    concept_id: str
    content_type: str
    headline: str
    blocks: list[TeachingBlock]
    grounding: str
