"""Deterministic selection of HOW to teach a concept, before anything is generated.

OPUS.md's requirement is precise: "The chosen strategy should depend on the concept, not
randomness" and "avoid repeating the same strategy frequently". Both are structural properties of
the *sequence* of explanations a student sees, and neither can be delegated to the LLM — a model
asked to "pick something different this time" has no reliable memory of what it already did, and
will happily produce its third analogy in a row while sincerely believing it has varied.

So selection lives here, in ordinary code, over data we already store: the node's type, the
student's knowledge state, and the strategies previously used on this concept (ContentItem.strategy).
The scoring mirrors the Learning Orchestrator's existing design — named components, no hidden
weights, a structured explanation that is pure serialization of the score rather than a second
inference. Ties break on strategy name, so identical inputs always yield an identical choice.
"""

import structlog
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import Concept, ConceptEdge, ContentItem, ReviewState
from app.pipeline.generation.strategies import STRATEGIES, Strategy
from app.pipeline.student_model.knowledge_state import state_ordinal

logger = structlog.get_logger()

# Component weights. Deliberately visible and few: the repetition penalties must dominate the fit
# bonuses, or a strategy that fits the concept perfectly would be chosen forever and Skip would
# stop producing variety — which is the entire feature.
W_NODE_TYPE_FIT = 2.0
W_MATH_NATIVE_ON_MATH = 2.5
W_LATEX_AVAILABLE = 1.0
W_STATE_HEADROOM = 0.5
W_MISCONCEPTION_URGENCY = 4.0
W_STRATEGY_REPEAT_PENALTY = -6.0  # per prior use of this exact strategy on this concept
W_FAMILY_REPEAT_PENALTY = -2.0  # per prior use of any strategy in the same family
W_RECENCY_PENALTY = -3.0  # the immediately-preceding strategy's family, extra-penalized


class StrategyScore(BaseModel):
    strategy: str
    family: str
    total_score: float
    components: dict[str, float]
    eligible: bool
    ineligible_reason: str | None = None


class StrategySelection(BaseModel):
    strategy: str
    family: str
    guidance: str
    score: float
    components: dict[str, float]
    considered: int
    # Why this and not the others — the literal decision trace, same contract as the orchestrator's
    # explanation: serialized from the score, never a post-hoc rationalization.
    runners_up: list[str]


def _prior_strategies(db: Session, concept_id: str) -> list[str]:
    """Strategies already used on this concept, oldest to newest.

    Rows predating the strategy column have strategy=NULL; they are dropped rather than counted,
    since "unknown strategy" is not evidence that any particular strategy was used.
    """
    rows = (
        db.query(ContentItem.strategy)
        .filter(ContentItem.concept_id == concept_id, ContentItem.strategy.isnot(None))
        .order_by(ContentItem.created_at.asc(), ContentItem.id.asc())
        .all()
    )
    return [strategy for (strategy,) in rows]


def _has_neighbor(db: Session, concept_id: str) -> bool:
    return (
        db.query(ConceptEdge.id)
        .filter((ConceptEdge.from_concept_id == concept_id) | (ConceptEdge.to_concept_id == concept_id))
        .first()
        is not None
    )


def _eligibility(
    strategy: Strategy,
    concept: Concept,
    knowledge_state: str,
    misconception_pressure: int,
    has_neighbor: bool,
) -> str | None:
    """Returns None when eligible, else a human-readable reason it is not."""
    if not strategy.applies_to_node_type(concept.node_type):
        return f"node_type '{concept.node_type}' not in {sorted(strategy.node_types)}"
    if not strategy.applies_to_state(knowledge_state):
        return f"requires at least '{strategy.min_state}', student is '{knowledge_state}'"
    if strategy.requires_misconception and misconception_pressure <= 0:
        return "no unresolved misconception on this concept"
    if strategy.requires_neighbor and not has_neighbor:
        return "concept has no graph neighbour to compare against"
    return None


def score_strategies(
    db: Session,
    user_id: str,
    concept: Concept,
    exclude: set[str] | None = None,
) -> list[StrategyScore]:
    """Scores every strategy for this (concept, student). Sorted best-first; ties break on name."""
    exclude = exclude or set()

    review_state = (
        db.query(ReviewState).filter(ReviewState.user_id == user_id, ReviewState.concept_id == concept.id).first()
    )
    knowledge_state = review_state.knowledge_state if review_state else "unknown"
    misconception_pressure = review_state.misconception_pressure if review_state else 0

    has_neighbor = _has_neighbor(db, concept.id)
    prior = _prior_strategies(db, concept.id)
    prior_families = [s.family for s in STRATEGIES for p in prior if s.name == p]
    last_family = None
    if prior:
        for strategy in STRATEGIES:
            if strategy.name == prior[-1]:
                last_family = strategy.family

    is_math_node = concept.node_type != "concept"

    scores: list[StrategyScore] = []
    for strategy in STRATEGIES:
        reason = _eligibility(strategy, concept, knowledge_state, misconception_pressure, has_neighbor)
        if strategy.name in exclude:
            reason = reason or "explicitly excluded (already shown in this sequence)"

        components: dict[str, float] = {}

        # Fit: does this strategy suit this KIND of object?
        if strategy.node_types and concept.node_type in strategy.node_types:
            components["node_type_fit"] = W_NODE_TYPE_FIT
        if strategy.is_math_native and is_math_node:
            components["math_native"] = W_MATH_NATIVE_ON_MATH
        if strategy.prefers_latex and concept.latex:
            components["latex_available"] = W_LATEX_AVAILABLE

        # Headroom: how far above the strategy's floor the student already is. A small nudge —
        # enough to prefer a proof sketch for a student well past the bar over one barely at it.
        components["state_headroom"] = W_STATE_HEADROOM * (
            state_ordinal(knowledge_state) - state_ordinal(strategy.min_state)
        )

        if strategy.requires_misconception and misconception_pressure > 0:
            components["misconception_urgency"] = W_MISCONCEPTION_URGENCY * min(misconception_pressure, 3)

        # Diversity. These are what make the fifth Skip worth pressing.
        repeats = prior.count(strategy.name)
        if repeats:
            components["strategy_repeat"] = W_STRATEGY_REPEAT_PENALTY * repeats
        family_repeats = prior_families.count(strategy.family)
        if family_repeats:
            components["family_repeat"] = W_FAMILY_REPEAT_PENALTY * family_repeats
        if last_family is not None and strategy.family == last_family:
            components["followed_same_family"] = W_RECENCY_PENALTY

        scores.append(
            StrategyScore(
                strategy=strategy.name,
                family=strategy.family,
                total_score=sum(components.values()),
                components=components,
                eligible=reason is None,
                ineligible_reason=reason,
            )
        )

    scores.sort(key=lambda s: (not s.eligible, -s.total_score, s.strategy))
    return scores


def select_strategy(
    db: Session,
    user_id: str,
    concept: Concept,
    exclude: set[str] | None = None,
) -> StrategySelection | None:
    """Picks the single best way to teach this concept right now.

    Returns None only when nothing is eligible at all — which is a real state, not a failure: a
    brand-new prose concept with no misconception and no neighbours genuinely has only a handful
    of coherent things that can be done with it, and the caller (Skip) needs to be able to say
    "there is nothing further to say about this from a new angle" rather than repeat itself.
    """
    scores = score_strategies(db, user_id, concept, exclude)
    eligible = [score for score in scores if score.eligible]
    if not eligible:
        logger.info("strategy.none_eligible", concept_id=concept.id, node_type=concept.node_type)
        return None

    from app.pipeline.generation.strategies import get_strategy

    winner = eligible[0]
    strategy = get_strategy(winner.strategy)
    assert strategy is not None  # winner came from STRATEGIES by construction

    logger.info(
        "strategy.selected",
        concept_id=concept.id,
        node_type=concept.node_type,
        strategy=winner.strategy,
        family=winner.family,
        score=winner.total_score,
    )
    return StrategySelection(
        strategy=winner.strategy,
        family=winner.family,
        guidance=strategy.guidance,
        score=winner.total_score,
        components=winner.components,
        considered=len(scores),
        runners_up=[score.strategy for score in eligible[1:4]],
    )
