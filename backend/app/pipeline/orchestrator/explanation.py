from pydantic import BaseModel

from app.pipeline.orchestrator.scoring import ScoreBreakdown

# Maps internal component names to the human-facing phrasing from STEP4_MILESTONE2.MD's own
# example ("forgetting probability is high", "transfer potential is high", "curiosity score is
# high", "cognitive load is acceptable") — kept as an explicit table, not string-formatting the
# raw field name, so the wording is a deliberate choice, not an accident of naming.
FACTOR_LABELS = {
    "expected_learning_gain": "expected learning gain",
    "novelty": "novelty",
    "retention_benefit": "forgetting probability",
    "transfer_potential": "transfer potential",
    "connection_potential": "connection potential",
    "curiosity": "curiosity score",
    "cognitive_load": "cognitive load",
    "current_mastery": "mastery gap",
    "time_since_last_interaction": "time since last review",
    "knowledge_state": "foundational priority",
    "concept_maturity": "concept maturity gap",
}

LOW_THRESHOLD = 0.33
HIGH_THRESHOLD = 0.66


class ExplanationFactor(BaseModel):
    factor: str
    label: str  # e.g. "forgetting probability is high"
    raw_value: float
    contribution: float
    level: str  # low | medium | high (acceptable/elevated for cognitive_load)


class Explanation(BaseModel):
    top_factors: list[ExplanationFactor]
    all_factors: list[ExplanationFactor]
    total_score: float


def _level_for(component: str, raw_value: float) -> str:
    if component == "cognitive_load":
        if raw_value < LOW_THRESHOLD:
            return "acceptable"
        if raw_value < HIGH_THRESHOLD:
            return "elevated"
        return "high"
    if raw_value < LOW_THRESHOLD:
        return "low"
    if raw_value < HIGH_THRESHOLD:
        return "medium"
    return "high"


def build_explanation(breakdown: ScoreBreakdown, top_n: int = 4) -> Explanation:
    """Tier-1 explainability (docs/intelligence-layer-design.md §10): pure serialization of the
    already-computed score breakdown, not a new inference — the literal decision trace, not a
    rationalization. Machine-readable: every factor is a structured record, not prose."""
    all_factors = []
    for component, raw_value in breakdown.components.items():
        display_name = FACTOR_LABELS[component]
        level = _level_for(component, raw_value)
        all_factors.append(
            ExplanationFactor(
                factor=component,
                label=f"{display_name} is {level}",
                raw_value=raw_value,
                contribution=breakdown.contributions[component],
                level=level,
            )
        )

    top_factors = sorted(all_factors, key=lambda f: abs(f.contribution), reverse=True)[:top_n]
    return Explanation(top_factors=top_factors, all_factors=all_factors, total_score=breakdown.total_score)
