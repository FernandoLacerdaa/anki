from pydantic import BaseModel

from app.pipeline.connection_discovery.scoring import ConnectionScoreBreakdown

FACTOR_LABELS = {
    "educational_value": "educational value",
    "novelty": "novelty",
    "transfer_learning_potential": "transfer learning potential",
    "surprise": "surprise",
    "conceptual_distance": "conceptual distance",
    "graph_distance": "graph distance",
    "student_readiness": "student readiness",
    "prerequisite_completeness": "prerequisite completeness",
    "current_curiosity": "current curiosity",
    "future_usefulness": "future usefulness",
}

LOW_THRESHOLD = 0.33
HIGH_THRESHOLD = 0.66


class ConnectionExplanationFactor(BaseModel):
    factor: str
    label: str
    raw_value: float
    contribution: float
    level: str  # low | medium | high


class ConnectionExplanation(BaseModel):
    top_factors: list[ConnectionExplanationFactor]
    all_factors: list[ConnectionExplanationFactor]
    total_score: float


def _level_for(raw_value: float) -> str:
    if raw_value < LOW_THRESHOLD:
        return "low"
    if raw_value < HIGH_THRESHOLD:
        return "medium"
    return "high"


def build_connection_explanation(breakdown: ConnectionScoreBreakdown, top_n: int = 4) -> ConnectionExplanation:
    """Same principle as Milestone2's explainability: pure serialization of the already-computed
    deterministic score, not a new inference — "every score must be explainable" (Milestone3)."""
    all_factors = [
        ConnectionExplanationFactor(
            factor=component,
            label=f"{FACTOR_LABELS[component]} is {_level_for(raw_value)}",
            raw_value=raw_value,
            contribution=breakdown.contributions[component],
            level=_level_for(raw_value),
        )
        for component, raw_value in breakdown.components.items()
    ]
    top_factors = sorted(all_factors, key=lambda f: abs(f.contribution), reverse=True)[:top_n]
    return ConnectionExplanation(top_factors=top_factors, all_factors=all_factors, total_score=breakdown.total_score)
