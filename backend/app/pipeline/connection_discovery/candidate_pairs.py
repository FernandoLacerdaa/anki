import structlog
from sqlalchemy.orm import Session

from app.db.models import Concept, ConceptEdge, ConnectionOpportunity
from app.pipeline.connection_discovery.types import ConnectionCandidatePair
from app.pipeline.extraction.embedding_codec import decode_embedding
from app.pipeline.similarity import cosine_similarity

logger = structlog.get_logger()

SIMILARITY_BAND_LOW = 0.55  # below this: not meaningfully related
SIMILARITY_BAND_HIGH = 0.85  # above this: near-duplicate territory (concept dedup's own 0.87 threshold), not a "discovery"


def _document_buckets(concepts: list[Concept]) -> dict[str | None, list[Concept]]:
    buckets: dict[str | None, list[Concept]] = {}
    for concept in concepts:
        buckets.setdefault(concept.document_id, []).append(concept)
    return buckets


def generate_cross_document_pairs(concepts: list[Concept]) -> list[tuple[Concept, Concept]]:
    """Stage 1 — Candidate Pair Generation. Deliberately prunes same-document pairs before
    anything else: those are already covered by Step3's extraction-time relationship
    extraction, and skipping them is what keeps this from being a blind O(N²) scan over the
    whole graph — the interesting, undiscovered connections are the cross-document ones
    (docs/intelligence-layer-design.md §5's own framing)."""
    buckets = _document_buckets(concepts)
    doc_ids = list(buckets.keys())
    pairs: list[tuple[Concept, Concept]] = []
    for i, doc_a in enumerate(doc_ids):
        for doc_b in doc_ids[i + 1 :]:
            # None (no source document) pairs with everything — still cross-checked, just not
            # excluded by the "same document" rule since there's no document to compare.
            if doc_a is not None and doc_b is not None and doc_a == doc_b:
                continue
            for concept_a, concept_b in ((a, b) for a in buckets[doc_a] for b in buckets[doc_b]):
                pairs.append((concept_a, concept_b))
    return pairs


def filter_existing_relationships(db: Session, pairs: list[tuple[Concept, Concept]]) -> list[tuple[Concept, Concept]]:
    """Stage 2 — Graph-based Filtering. Drops pairs that already have a `ConceptEdge` (nothing
    to discover — already connected) or an existing `ConnectionOpportunity` row, in either
    order (dedup against prior discovery runs)."""
    if not pairs:
        return []

    concept_ids = {c.id for pair in pairs for c in pair}
    existing_edges = (
        db.query(ConceptEdge.from_concept_id, ConceptEdge.to_concept_id)
        .filter(ConceptEdge.from_concept_id.in_(concept_ids), ConceptEdge.to_concept_id.in_(concept_ids))
        .all()
    )
    existing_opportunities = (
        db.query(ConnectionOpportunity.concept_a_id, ConnectionOpportunity.concept_b_id)
        .filter(ConnectionOpportunity.concept_a_id.in_(concept_ids), ConnectionOpportunity.concept_b_id.in_(concept_ids))
        .all()
    )

    excluded_pairs = set()
    for from_id, to_id in existing_edges:
        excluded_pairs.add(frozenset((from_id, to_id)))
    for a_id, b_id in existing_opportunities:
        excluded_pairs.add(frozenset((a_id, b_id)))

    return [pair for pair in pairs if frozenset((pair[0].id, pair[1].id)) not in excluded_pairs]


def filter_by_similarity_band(
    pairs: list[tuple[Concept, Concept]], low: float = SIMILARITY_BAND_LOW, high: float = SIMILARITY_BAND_HIGH
) -> list[ConnectionCandidatePair]:
    """Stage 3 — Similarity Search. Reuses each concept's embedding computed once at ingestion
    time (Step3's `ConceptResolver`) — no new embedding-provider calls here at all, which is
    the "cache aggressively" requirement satisfied for free. Concepts without a stored
    embedding (shouldn't normally happen post-ingestion, but is possible for hand-inserted
    fixtures) are skipped, not treated as similarity 0."""
    results = []
    for concept_a, concept_b in pairs:
        if concept_a.embedding is None or concept_b.embedding is None:
            continue
        similarity = cosine_similarity(decode_embedding(concept_a.embedding), decode_embedding(concept_b.embedding))
        if low <= similarity <= high:
            results.append(
                ConnectionCandidatePair(
                    concept_a_id=concept_a.id,
                    concept_a_name=concept_a.name,
                    concept_b_id=concept_b.id,
                    concept_b_name=concept_b.name,
                    embedding_similarity=similarity,
                    shared_prerequisite_ids=[],  # filled in by structural_patterns.py (Stage 4)
                    graph_distance=None,
                )
            )
    return results
