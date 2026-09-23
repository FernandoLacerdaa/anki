from pydantic import BaseModel


class GraphNode(BaseModel):
    id: str
    name: str
    knowledge_state: str
    mastery: float


class GraphEdge(BaseModel):
    from_id: str
    to_id: str
    relation_type: str


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class KnowledgeGap(BaseModel):
    concept_name: str
    prerequisite_name: str
    prerequisite_mastery: float


class RecentlyMasteredConcept(BaseModel):
    concept_name: str
    mastery: float


class DashboardSummary(BaseModel):
    concepts_total: int
    concepts_by_knowledge_state: dict[str, int]
    mastery_avg: float
    transfer_ability_avg: float
    curiosity_avg: float
    misconceptions_open: int
    misconceptions_resolved: int
    # Knowledge Expansion (FEATURES.md): surrounding knowledge queued to deepen the student's
    # understanding of concepts they're already learning.
    expansions_total: int
    expansions_pending: int
    knowledge_gaps: list[KnowledgeGap]
    recently_mastered: list[RecentlyMasteredConcept]
