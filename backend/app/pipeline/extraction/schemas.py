from pydantic import BaseModel

RELATION_TYPES = ["prerequisite", "generalizes", "sibling", "application", "contrasts"]


class CandidateConcept(BaseModel):
    title: str
    summary: str
    confidence: float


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
                },
                "required": ["title", "summary", "confidence"],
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
