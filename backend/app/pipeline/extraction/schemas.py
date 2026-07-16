from pydantic import BaseModel, field_validator

# The knowledge graph's node ontology. "concept" is the pre-existing prose node and remains the
# default; the rest make mathematics first-class rather than prose that happens to contain
# symbols. A formula the student can restate but not *derive* is a different educational object
# from one they can, and the graph now has the vocabulary to say so.
NODE_TYPES = [
    "concept",
    "formula",
    "theorem",
    "lemma",
    "definition",
    "proof",
    "derivation",
    "optimization_objective",
    "algorithm",
]

# Conceptual relations (unchanged — Step 3's contract).
CONCEPTUAL_RELATION_TYPES = ["prerequisite", "generalizes", "sibling", "application", "contrasts"]

# Mathematical relations. These are the edges that make the graph able to answer "why does this
# formula look like this?" instead of only "what is near this formula?".
MATHEMATICAL_RELATION_TYPES = [
    "derives_from",
    "depends_on",
    "special_case_of",
    "equivalent_to",
    "introduces_assumption",
    "approximates",  # A is an approximation of B under stated conditions (FEATURES.md)
]

RELATION_TYPES = CONCEPTUAL_RELATION_TYPES + MATHEMATICAL_RELATION_TYPES

# Node types whose educational content is primarily mathematical — used by the strategy selector
# to decide whether a derivation/proof-sketch/worked-example is even a coherent thing to teach.
MATHEMATICAL_NODE_TYPES = {"formula", "theorem", "lemma", "proof", "derivation", "optimization_objective"}


class CandidateConcept(BaseModel):
    title: str
    summary: str
    confidence: float
    node_type: str = "concept"
    # Verbatim notation, when the node is mathematical. Preserved exactly as it appears in the
    # source — the point is to keep the structure the author wrote, not a prose retelling of it.
    latex: str | None = None

    @field_validator("node_type")
    @classmethod
    def _known_node_type(cls, value: str) -> str:
        # A model that invents a node type gets folded back to the safe default rather than
        # poisoning the graph with a type nothing downstream knows how to teach.
        return value if value in NODE_TYPES else "concept"


class CandidateEdge(BaseModel):
    from_title: str
    to_title: str
    relation_type: str
    confidence: float


class ExtractionResult(BaseModel):
    concepts: list[CandidateConcept]
    edges: list[CandidateEdge]


EXTRACTION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "concepts": {
            "type": "array",
            "minItems": 0,
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                    "confidence": {"type": "number"},
                    "node_type": {
                        "type": "string",
                        "enum": NODE_TYPES,
                        "description": "The kind of educational object this is. Use the specific mathematical type whenever one fits — 'concept' is the fallback for prose ideas, not the default for everything.",
                    },
                    "latex": {
                        "type": ["string", "null"],
                        "description": "For mathematical nodes: the notation itself, in LaTeX, exactly as the source states it (no paraphrasing, no simplification). null for prose concepts.",
                    },
                },
                "required": ["title", "summary", "confidence", "node_type", "latex"],
                "additionalProperties": False,
            },
        },
        "edges": {
            "type": "array",
            "minItems": 0,
            "items": {
                "type": "object",
                "properties": {
                    "from_title": {"type": "string"},
                    "to_title": {"type": "string"},
                    "relation_type": {"type": "string", "enum": RELATION_TYPES},
                    "confidence": {"type": "number"},
                },
                "required": ["from_title", "to_title", "relation_type", "confidence"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["concepts", "edges"],
    "additionalProperties": False,
}
