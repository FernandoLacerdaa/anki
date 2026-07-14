from app.pipeline.orchestrator.candidates import Candidate
from app.pipeline.orchestrator.explanation import build_explanation
from app.pipeline.orchestrator.scoring import ScoreBreakdown


def _breakdown(**component_overrides) -> ScoreBreakdown:
    candidate = Candidate(concept_id="c1", concept_name="C", content_type="recall", source="review", knowledge_state="recallable")
    base = {
        "expected_learning_gain": 0.1,
        "novelty": 0.1,
        "retention_benefit": 0.1,
        "transfer_potential": 0.1,
        "connection_potential": 0.1,
        "curiosity": 0.1,
        "cognitive_load": 0.1,
        "current_mastery": 0.1,
        "time_since_last_interaction": 0.1,
        "knowledge_state": 0.1,
        "concept_maturity": 0.1,
    }
    base.update(component_overrides)
    contributions = {name: (-value if name == "cognitive_load" else value) for name, value in base.items()}
    return ScoreBreakdown(candidate=candidate, components=base, contributions=contributions, total_score=sum(contributions.values()))


def test_high_value_gets_high_level_label():
    breakdown = _breakdown(retention_benefit=0.9)
    explanation = build_explanation(breakdown)
    factor = next(f for f in explanation.all_factors if f.factor == "retention_benefit")
    assert factor.level == "high"
    assert factor.label == "forgetting probability is high"


def test_low_value_gets_low_level_label():
    breakdown = _breakdown(curiosity=0.05)
    explanation = build_explanation(breakdown)
    factor = next(f for f in explanation.all_factors if f.factor == "curiosity")
    assert factor.level == "low"
    assert factor.label == "curiosity score is low"


def test_cognitive_load_uses_acceptable_elevated_high_not_low_medium_high():
    low = build_explanation(_breakdown(cognitive_load=0.05))
    mid = build_explanation(_breakdown(cognitive_load=0.5))
    high = build_explanation(_breakdown(cognitive_load=0.9))

    def level_of(explanation):
        return next(f for f in explanation.all_factors if f.factor == "cognitive_load").level

    assert level_of(low) == "acceptable"
    assert level_of(mid) == "elevated"
    assert level_of(high) == "high"


def test_top_factors_capped_and_sorted_by_absolute_contribution():
    breakdown = _breakdown(retention_benefit=0.95, transfer_potential=0.9, curiosity=0.85, cognitive_load=0.8)
    explanation = build_explanation(breakdown, top_n=3)

    assert len(explanation.top_factors) == 3
    contributions = [abs(f.contribution) for f in explanation.top_factors]
    assert contributions == sorted(contributions, reverse=True)
    assert {f.factor for f in explanation.top_factors} == {"retention_benefit", "transfer_potential", "curiosity"}


def test_all_factors_present_for_every_component():
    breakdown = _breakdown()
    explanation = build_explanation(breakdown)
    assert {f.factor for f in explanation.all_factors} == set(breakdown.components.keys())
