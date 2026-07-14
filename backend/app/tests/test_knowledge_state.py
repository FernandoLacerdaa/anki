from app.db.models import ReviewState
from app.pipeline.student_model.knowledge_state import derive_knowledge_state


def _state(**overrides) -> ReviewState:
    rs = ReviewState(user_id="u", concept_id="c")
    rs.retrievability = overrides.get("retrievability", 1.0)
    rs.reps = overrides.get("reps", 0)
    rs.mental_model_maturity = overrides.get("mental_model_maturity", 0.0)
    rs.transfer_ability = overrides.get("transfer_ability", 0.0)
    rs.stability = overrides.get("stability", 0.0)
    return rs


def _derive(previous_state, rs, response_type, content_type, has_neighbor=False, pre_review_retrievability=1.0):
    return derive_knowledge_state(previous_state, rs, response_type, content_type, has_neighbor, pre_review_retrievability)


def test_unknown_to_recognized_on_first_correct():
    rs = _state()
    assert _derive("unknown", rs, "knew_it", "recall") == "recognized"


def test_unknown_to_seen_on_first_wrong():
    rs = _state()
    assert _derive("unknown", rs, "didnt_know", "recall") == "seen"


def test_engagement_only_response_never_changes_state():
    rs = _state()
    assert _derive("recallable", rs, "interesting", "curiosity") == "recallable"
    assert _derive("recallable", rs, "explain_more", "recall") == "recallable"


def test_recognized_to_recallable_requires_reps_and_retrievability():
    rs = _state(reps=2, retrievability=0.8)
    assert _derive("recognized", rs, "knew_it", "recall", pre_review_retrievability=0.8) == "recallable"

    rs_low_reps = _state(reps=1, retrievability=0.9)
    assert _derive("recognized", rs_low_reps, "knew_it", "recall", pre_review_retrievability=0.9) == "recognized"

    rs_low_retrievability = _state(reps=3, retrievability=0.5)
    assert _derive("recognized", rs_low_retrievability, "knew_it", "recall", pre_review_retrievability=0.5) == "recognized"


def test_recallable_to_understood_requires_maturity():
    rs = _state(mental_model_maturity=0.6)
    assert _derive("recallable", rs, "knew_it", "why_question") == "understood"

    rs_low_maturity = _state(mental_model_maturity=0.2)
    assert _derive("recallable", rs_low_maturity, "knew_it", "recall") == "recallable"


def test_understood_to_connected_requires_connection_type_and_neighbor():
    rs = _state()
    assert _derive("understood", rs, "knew_it", "connection", has_neighbor=True) == "connected"
    # wrong content_type, even with a qualifying neighbor, doesn't advance
    assert _derive("understood", rs, "knew_it", "recall", has_neighbor=True) == "understood"
    # right content_type but no qualifying neighbor doesn't advance
    assert _derive("understood", rs, "knew_it", "connection", has_neighbor=False) == "understood"


def test_connected_to_mastered_requires_transfer_and_stability():
    rs = _state(transfer_ability=0.7, stability=45.0)
    assert _derive("connected", rs, "knew_it", "deep_question") == "mastered"

    rs_low_stability = _state(transfer_ability=0.9, stability=5.0)
    assert _derive("connected", rs_low_stability, "knew_it", "deep_question") == "connected"


def test_mastered_stays_mastered_teachable_deferred():
    rs = _state(transfer_ability=0.9, stability=100.0)
    assert _derive("mastered", rs, "knew_it", "recall") == "mastered"


def test_decay_to_forgotten_from_any_decayable_state_using_pre_review_retrievability():
    # rs.retrievability (post-review) is high — what matters for the decay check is the
    # pre-review value, which simulates "already decayed by the time this response happened."
    rs = _state(retrievability=0.95)
    for prior in ("recognized", "recallable", "understood", "connected", "mastered"):
        assert _derive(prior, rs, "didnt_know", "recall", pre_review_retrievability=0.1) == "forgotten"


def test_decay_with_correct_answer_goes_straight_to_recovered():
    rs = _state(retrievability=0.95)
    assert _derive("recallable", rs, "knew_it", "recall", pre_review_retrievability=0.1) == "recovered"


def test_stored_forgotten_recovers_on_correct_and_stays_forgotten_on_wrong():
    rs = _state(retrievability=0.5)
    assert _derive("forgotten", rs, "knew_it", "recall", pre_review_retrievability=0.5) == "recovered"
    assert _derive("forgotten", rs, "didnt_know", "recall", pre_review_retrievability=0.5) == "forgotten"


def test_recovered_behaves_like_recallable_going_forward():
    rs_high_maturity = _state(mental_model_maturity=0.9, retrievability=0.9)
    assert _derive("recovered", rs_high_maturity, "knew_it", "why_question", pre_review_retrievability=0.9) == "understood"

    rs_low_maturity = _state(mental_model_maturity=0.1, retrievability=0.9)
    assert _derive("recovered", rs_low_maturity, "knew_it", "recall", pre_review_retrievability=0.9) == "recallable"
