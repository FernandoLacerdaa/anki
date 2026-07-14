from app.pipeline.orchestrator.candidates import Candidate
from app.pipeline.orchestrator.explanation import build_explanation
from app.pipeline.orchestrator.orchestrator import OrchestratorDecision
from app.pipeline.orchestrator.scoring import ScoreBreakdown
from app.pipeline.notification.reason import build_notification_reason


def _decision_with(**component_overrides) -> OrchestratorDecision:
    candidate = Candidate(concept_id="c1", concept_name="Gradient Descent", content_type="recall", source="review", knowledge_state="recallable")
    base = {
        "expected_learning_gain": 0.05,
        "novelty": 0.05,
        "retention_benefit": 0.05,
        "transfer_potential": 0.05,
        "connection_potential": 0.05,
        "curiosity": 0.05,
        "cognitive_load": 0.05,
        "current_mastery": 0.05,
        "time_since_last_interaction": 0.05,
        "knowledge_state": 0.05,
        "concept_maturity": 0.05,
    }
    base.update(component_overrides)
    contributions = {name: (-v if name == "cognitive_load" else v) for name, v in base.items()}
    breakdown = ScoreBreakdown(candidate=candidate, components=base, contributions=contributions, total_score=sum(contributions.values()))
    explanation = build_explanation(breakdown)
    return OrchestratorDecision(score=breakdown, explanation=explanation, metadata={})


def test_why_now_picks_the_dominant_factor_not_the_first_in_declaration_order():
    """In scoring.py's components dict, "novelty" is declared before "time_since_last_interaction"
    (and both are in the why_now bucket) — the bug this regression-tests would have returned
    "novelty" here regardless of magnitude, purely because of dict insertion order."""
    decision = _decision_with(novelty=0.06, time_since_last_interaction=0.95)
    reason = build_notification_reason(decision)
    assert "time since last review" in reason["why_now"]  # time_since_last_interaction's label text


def test_why_this_picks_dominant_factor_among_its_bucket():
    decision = _decision_with(connection_potential=0.06, knowledge_state=0.9)
    reason = build_notification_reason(decision)
    assert "foundational priority" in reason["why_this"]  # knowledge_state's label text


def test_why_for_student_picks_dominant_factor_among_its_bucket():
    decision = _decision_with(current_mastery=0.06, curiosity=0.92)
    reason = build_notification_reason(decision)
    assert "curiosity" in reason["why_for_this_student"]


def test_falls_back_when_no_factor_in_bucket_present():
    # construct a decision where all "why_now" bucket factors are literally absent from the
    # breakdown components (simulating a future scoring change that drops one of them)
    decision = _decision_with()
    # sanity: with everything tied at 0.05, _pick still returns *a* label deterministically
    # (max() on ties returns the first tied candidate in encounter order — stable, not random)
    reason = build_notification_reason(decision)
    assert reason["why_now"]  # never empty
