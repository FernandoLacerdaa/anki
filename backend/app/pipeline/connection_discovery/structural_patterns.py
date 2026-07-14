from collections import defaultdict, deque

from sqlalchemy.orm import Session

from app.db.models import Concept, ConceptEdge
from app.pipeline.connection_discovery.types import ConnectionCandidatePair

MAX_GRAPH_DISTANCE_DEPTH = 6  # beyond this, treat as "no meaningfully close path" rather than searching indefinitely


def _load_edges_for_user(db: Session, user_id: str) -> list[ConceptEdge]:
    concept_ids = [concept_id for (concept_id,) in db.query(Concept.id).filter(Concept.user_id == user_id).all()]
    if not concept_ids:
        return []
    return (
        db.query(ConceptEdge)
        .filter(ConceptEdge.from_concept_id.in_(concept_ids), ConceptEdge.to_concept_id.in_(concept_ids))
        .all()
    )


def shared_prerequisites(edges: list[ConceptEdge], concept_a_id: str, concept_b_id: str) -> list[str]:
    """Structural pattern: two concepts that require the same foundation are a strong signal
    for a genuine connection, independent of embedding similarity — edge (from=X, to=Y,
    relation_type='prerequisite') means "X must be understood before Y" (Step3's extraction
    prompt), so a shared prerequisite of A and B is any X with that edge into both."""
    prereqs_a = {e.from_concept_id for e in edges if e.to_concept_id == concept_a_id and e.relation_type == "prerequisite"}
    prereqs_b = {e.from_concept_id for e in edges if e.to_concept_id == concept_b_id and e.relation_type == "prerequisite"}
    return sorted(prereqs_a & prereqs_b)


def _build_adjacency(edges: list[ConceptEdge]) -> dict[str, set[str]]:
    adjacency: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        adjacency[edge.from_concept_id].add(edge.to_concept_id)
        adjacency[edge.to_concept_id].add(edge.from_concept_id)
    return adjacency


def graph_distance(
    adjacency: dict[str, set[str]], concept_a_id: str, concept_b_id: str, max_depth: int = MAX_GRAPH_DISTANCE_DEPTH
) -> int | None:
    """BFS shortest path treating edges as undirected (connection-worthiness doesn't care about
    prerequisite direction, only overall graph proximity). None = no path within max_depth hops
    — including two concepts with no path at all, which is itself informative: a totally
    unconnected pair is exactly the kind of undiscovered relationship this milestone looks for."""
    if concept_a_id == concept_b_id:
        return 0
    visited = {concept_a_id}
    queue = deque([(concept_a_id, 0)])
    while queue:
        node, distance = queue.popleft()
        if distance >= max_depth:
            continue
        for neighbor in adjacency.get(node, ()):
            if neighbor == concept_b_id:
                return distance + 1
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, distance + 1))
    return None


def enrich_with_structural_patterns(
    db: Session, user_id: str, pairs: list[ConnectionCandidatePair]
) -> list[ConnectionCandidatePair]:
    """Stage 4 — Structural Pattern Detection. Loads the user's edge set once (not per pair) and
    reuses it across every candidate, rather than re-querying per pair."""
    edges = _load_edges_for_user(db, user_id)
    adjacency = _build_adjacency(edges)

    enriched = []
    for pair in pairs:
        enriched.append(
            pair.model_copy(
                update={
                    "shared_prerequisite_ids": shared_prerequisites(edges, pair.concept_a_id, pair.concept_b_id),
                    "graph_distance": graph_distance(adjacency, pair.concept_a_id, pair.concept_b_id),
                }
            )
        )
    return enriched
