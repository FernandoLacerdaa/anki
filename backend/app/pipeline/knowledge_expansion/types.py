"""Vocabulary for the Knowledge Expansion Engine (FEATURES.md).

This engine replaces the philosophy of the old Connection Discovery Engine. That engine searched
for relationships *between uploaded documents* — which, as more documents accumulate, increasingly
manufactures weak or accidental overlaps, and is not how an excellent professor teaches. A great
professor does not thumb through every notebook the student has ever written looking for
coincidences; they expand the current lesson using their own expertise.

So the unit here is not a *pair* of concepts from different PDFs. It is a single concept from the
current material, plus a specific piece of surrounding knowledge that an outstanding professor
would naturally teach and that is *not written in the notes*. The document defines the context;
the LLM contributes the expertise.
"""

from pydantic import BaseModel, field_validator

# The kinds of surrounding knowledge worth teaching beyond the notes. Open, extensible list (one
# line to add one), mirroring the connection-type vocabulary's design — never a DB enum or schema
# change. Ordered roughly from "makes the idea click" to "shows where it breaks / goes deeper".
EXPANSION_TYPES = [
    "hidden_intuition",
    "mathematical_motivation",
    "derivation",
    "proof_idea",
    "assumption",
    "equivalent_formulation",
    "historical_context",
    "engineering_application",
    "research_relevance",
    "interview_relevance",
    "optimization_perspective",
    "geometric_intuition",
    "probabilistic_intuition",
    "computational_interpretation",
    "limitation",
    "failure_mode",
    "representative_example",
    "visualization",
    "implementation",
    "surprising_consequence",
    "deeper_abstraction",
]

DIFFICULTY_LEVELS = ["beginner", "intermediate", "advanced"]


class ExpansionCandidate(BaseModel):
    """One proposed expansion of a concept — a piece of knowledge surrounding the topic that goes
    beyond what the notes state. Produced by the LLM (this is where its subject expertise enters);
    the engine decides deterministically which concepts to expand and which candidates to keep."""

    expansion_type: str
    title: str
    # The actual knowledge — the thing an outstanding professor would say. Not a description of a
    # thing that could be taught, the teaching itself, stated specifically enough that it could
    # apply to this concept and few others.
    insight: str
    teaching_angle: str
    # 0..1, the LLM's own estimate of how much this deepens understanding. Used for ranking, with
    # deterministic tie-breaks — the orchestration stays deterministic even though the expertise
    # is the model's.
    educational_value: float
    difficulty: str
    # The LLM's honest self-flag: is this actually already stated in the notes? If so it is not an
    # *expansion*, and the engine drops it — the whole point is to add what is NOT written.
    already_in_notes: bool

    @field_validator("expansion_type")
    @classmethod
    def _known_type(cls, value: str) -> str:
        return value if value in EXPANSION_TYPES else "hidden_intuition"

    @field_validator("difficulty")
    @classmethod
    def _known_difficulty(cls, value: str) -> str:
        return value if value in DIFFICULTY_LEVELS else "intermediate"


class ExpansionResult(BaseModel):
    expansions: list[ExpansionCandidate]
