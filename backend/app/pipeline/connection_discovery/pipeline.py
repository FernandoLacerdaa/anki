import json

import structlog
from sqlalchemy.orm import Session

from app.core.observability import timed_stage
from app.db.models import Concept, ConnectionOpportunity
from app.pipeline.connection_discovery.candidate_pairs import (
    filter_by_similarity_band,
    filter_existing_relationships,
    generate_cross_document_pairs,
)
from app.pipeline.connection_discovery.llm_validation import validate_connection
from app.pipeline.connection_discovery.scoring import ConnectionScoringWeights, score_pair
from app.pipeline.connection_discovery.structural_patterns import enrich_with_structural_patterns

logger = structlog.get_logger()

DEFAULT_TOP_K = 5
MIN_CONFIDENCE_TO_QUEUE = 0.5  # below this, the LLM's own validation isn't confident enough to surface as "pending"


async def discover_connections(
    db: Session, user_id: str, top_k: int = DEFAULT_TOP_K, weights: ConnectionScoringWeights | None = None
) -> tuple[list[ConnectionOpportunity], dict[str, int]]:
    """The full Milestone3 pipeline: deterministic candidate generation -> graph filtering ->
    similarity search -> structural pattern detection -> ranking, THEN (only for the top_k
    ranked candidates) LLM validation -> persistence to the Teacher Queue. The LLM never
    searches or ranks — it only validates/enriches what the deterministic stages already chose
    (STEP4_MILESTONE3_CONNECTION_DISCOVERY_ENGINE.md's explicit "LLM USAGE" constraint)."""
    weights = weights or ConnectionScoringWeights()
    metrics: dict[str, int] = {}

    with timed_stage("candidate_pair_generation", user_id=user_id) as log:
        concepts = (
            db.query(Concept).filter(Concept.user_id == user_id, Concept.status == "active", Concept.embedding.isnot(None)).all()
        )
        raw_pairs = generate_cross_document_pairs(concepts)
        metrics["candidate_pairs_generated"] = len(raw_pairs)
        log.info("metric", **metrics)

    with timed_stage("graph_filtering", user_id=user_id) as log:
        filtered_pairs = filter_existing_relationships(db, raw_pairs)
        metrics["after_graph_filtering"] = len(filtered_pairs)
        log.info("metric", count=len(filtered_pairs))

    with timed_stage("similarity_search", user_id=user_id) as log:
        similar_pairs = filter_by_similarity_band(filtered_pairs)
        metrics["after_similarity_band"] = len(similar_pairs)
        log.info("metric", count=len(similar_pairs))

    with timed_stage("structural_pattern_detection", user_id=user_id) as log:
        enriched_pairs = enrich_with_structural_patterns(db, user_id, similar_pairs)
        log.info("metric", count=len(enriched_pairs))

    with timed_stage("connection_opportunity_ranking", user_id=user_id) as log:
        breakdowns = [score_pair(db, user_id, pair, weights) for pair in enriched_pairs]
        breakdowns.sort(key=lambda b: (-b.total_score, b.candidate.concept_a_id, b.candidate.concept_b_id))
        top_candidates = breakdowns[:top_k]
        metrics["ranked_for_llm_validation"] = len(top_candidates)
        log.info("metric", count=len(top_candidates))

    created: list[ConnectionOpportunity] = []
    with timed_stage("llm_validation_and_persistence", user_id=user_id) as log:
        for breakdown in top_candidates:
            pair = breakdown.candidate
            validation = await validate_connection(pair)

            concept_a_id, concept_b_id = sorted((pair.concept_a_id, pair.concept_b_id))
            status = "pending" if (validation.is_genuine and validation.confidence >= MIN_CONFIDENCE_TO_QUEUE) else "rejected"

            opportunity = ConnectionOpportunity(
                concept_a_id=concept_a_id,
                concept_b_id=concept_b_id,
                connection_type=validation.connection_type,
                evidence=validation.evidence,
                confidence=validation.confidence,
                educational_value=breakdown.components["educational_value"],
                transfer_potential=breakdown.components["transfer_learning_potential"],
                estimated_learning_gain=breakdown.total_score,
                suggested_teaching_angle=validation.suggested_teaching_angle,
                difficulty=validation.difficulty,
                score_breakdown=json.dumps(
                    {"components": breakdown.components, "contributions": breakdown.contributions, "total_score": breakdown.total_score}
                ),
                status=status,
            )
            db.add(opportunity)
            created.append(opportunity)
            logger.info(
                "connection.validated",
                concept_a=pair.concept_a_name,
                concept_b=pair.concept_b_name,
                is_genuine=validation.is_genuine,
                status=status,
            )

        db.commit()
        for opportunity in created:
            db.refresh(opportunity)
        metrics["opportunities_created"] = len(created)
        metrics["opportunities_pending"] = sum(1 for o in created if o.status == "pending")
        log.info("metric", **{k: metrics[k] for k in ("opportunities_created", "opportunities_pending")})

    return created, metrics
