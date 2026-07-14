from pydantic import BaseModel

# Open, extensible vocabulary (STEP4_MILESTONE3's explicit requirement: "The architecture must
# allow adding new connection types without redesign"). This is a plain list, not a DB enum or
# Python Enum — adding a new type is a one-line addition here, never a schema/migration change.
# Structurally every candidate pair today is concept-to-concept (only the `concept` node type
# exists — Step2's knowledge_nodes generalization to Formula/Algorithm/Course is Milestone 5,
# not yet built), but the *type label* the LLM assigns already spans the fuller taxonomy below,
# so nothing here needs to change when those node types eventually ship.
CONNECTION_TYPES = [
    "concept_to_concept",
    "formula_to_formula",
    "algorithm_to_algorithm",
    "course_to_course",
    "cross_domain",  # e.g. mathematics -> machine learning, statistics -> optimization, programming -> mathematics
    "historical_evolution",
    "prerequisite_chain",
    "real_world_application",
    "interview_relevance",
    "research_relevance",
    "common_misconception",
    "equivalent_formulation",
    "generalization",
    "specialization",
    "duality",
    "pattern_similarity",
    "shared_assumptions",
    "different_interpretation",
]

DIFFICULTY_LEVELS = ["beginner", "intermediate", "advanced"]


class ConnectionCandidatePair(BaseModel):
    """A pair of concepts worth checking for a genuine connection — the output of the
    deterministic candidate-generation + filtering + similarity + structural-pattern stages,
    before any LLM involvement."""

    concept_a_id: str
    concept_a_name: str
    concept_b_id: str
    concept_b_name: str
    embedding_similarity: float
    shared_prerequisite_ids: list[str]
    graph_distance: int | None  # None = no path exists in the current graph


class ConnectionValidationResult(BaseModel):
    """The Connection Discovery Agent's structured output (Milestone3's "LLM validation" step —
    it only ever runs on the deterministic pipeline's top-ranked candidates, never for search)."""

    is_genuine: bool
    connection_type: str
    evidence: str
    confidence: float
    suggested_teaching_angle: str
    difficulty: str
