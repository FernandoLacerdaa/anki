"""Strategy selection: teaching variety as a structural property, not a hope (OPUS Tasks 2 & 5).

The claim under test is that a student pressing Skip repeatedly gets genuinely different ways of
thinking. That cannot be verified by inspecting one explanation — it is a property of the
sequence — so these tests drive the selector across a history and assert on what it refuses to
repeat.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Concept, ConceptEdge, ContentItem, ReviewState, User
from app.pipeline.generation.strategies import STRATEGIES, get_strategy
from app.pipeline.generation.strategy_selector import score_strategies, select_strategy

USER_ID = "11111111-1111-1111-1111-111111111111"


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path/'strategies.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add(User(id=USER_ID, email="s@example.com"))
    session.commit()
    yield session
    session.close()


def _concept(db, name="Least Squares", node_type="formula", latex=r"\hat\theta = (X^TX)^{-1}X^Ty"):
    concept = Concept(user_id=USER_ID, name=name, summary="s", node_type=node_type, latex=latex, status="active")
    db.add(concept)
    db.commit()
    return concept


def _state(db, concept, knowledge_state="understood", misconception_pressure=0):
    state = ReviewState(
        user_id=USER_ID,
        concept_id=concept.id,
        knowledge_state=knowledge_state,
        misconception_pressure=misconception_pressure,
    )
    db.add(state)
    db.commit()
    return state


def _already_taught(db, concept, strategy):
    db.add(ContentItem(concept_id=concept.id, content_type="opportunity", strategy=strategy, payload="{}"))
    db.commit()


class TestEligibility:
    def test_derivation_is_ineligible_for_a_prose_concept(self):
        # A prose idea with no mathematics behind it cannot be derived. Offering to derive it is
        # not a hard lesson, it is an incoherent one.
        derivation = get_strategy("derivation")
        assert not derivation.applies_to_node_type("concept")
        assert derivation.applies_to_node_type("formula")

    def test_proof_sketch_requires_the_student_to_at_least_recall_the_statement(self):
        proof_sketch = get_strategy("proof_sketch")
        assert not proof_sketch.applies_to_state("unknown")
        assert not proof_sketch.applies_to_state("recognized")
        assert proof_sketch.applies_to_state("understood")

    def test_misconception_correction_is_gated_on_an_actual_misconception(self, db):
        concept = _concept(db, node_type="concept", latex=None)
        _state(db, concept, "understood", misconception_pressure=0)

        scores = {s.strategy: s for s in score_strategies(db, USER_ID, concept)}
        assert not scores["misconception_correction"].eligible

        db.query(ReviewState).filter_by(concept_id=concept.id).update({"misconception_pressure": 2})
        db.commit()

        scores = {s.strategy: s for s in score_strategies(db, USER_ID, concept)}
        assert scores["misconception_correction"].eligible

    def test_misconception_correction_wins_outright_once_one_exists(self, db):
        concept = _concept(db)
        _state(db, concept, "understood", misconception_pressure=2)

        selection = select_strategy(db, USER_ID, concept)
        assert selection.strategy == "misconception_correction"

    def test_conceptual_comparison_requires_a_graph_neighbour(self, db):
        concept = _concept(db)
        _state(db, concept, "understood")

        scores = {s.strategy: s for s in score_strategies(db, USER_ID, concept)}
        assert not scores["conceptual_comparison"].eligible

        other = _concept(db, name="Ridge Regression")
        db.add(ConceptEdge(from_concept_id=concept.id, to_concept_id=other.id, relation_type="contrasts"))
        db.commit()

        scores = {s.strategy: s for s in score_strategies(db, USER_ID, concept)}
        assert scores["conceptual_comparison"].eligible

    def test_a_brand_new_prose_concept_still_has_something_to_offer(self, db):
        # The floor case: unknown state, no math, no neighbours, no misconception. Selection must
        # still find a coherent way to teach — intuition and analogy require nothing.
        concept = _concept(db, node_type="concept", latex=None)

        selection = select_strategy(db, USER_ID, concept)
        assert selection is not None
        assert selection.strategy in {"intuition", "analogy", "historical_motivation", "engineering_application"}


class TestMathematicalFit:
    def test_a_formula_prefers_a_math_native_strategy_over_generic_prose(self, db):
        concept = _concept(db, node_type="formula")
        _state(db, concept, "understood")

        selection = select_strategy(db, USER_ID, concept)
        strategy = get_strategy(selection.strategy)
        assert strategy.is_math_native, f"a formula was taught with {selection.strategy}, a prose strategy"

    def test_having_the_notation_boosts_strategies_that_lean_on_it(self, db):
        with_latex = _concept(db, name="With", node_type="formula", latex=r"e^{i\pi} + 1 = 0")
        without = _concept(db, name="Without", node_type="formula", latex=None)
        _state(db, with_latex, "understood")
        _state(db, without, "understood")

        scored_with = {s.strategy: s for s in score_strategies(db, USER_ID, with_latex)}
        scored_without = {s.strategy: s for s in score_strategies(db, USER_ID, without)}

        assert scored_with["derivation"].total_score > scored_without["derivation"].total_score
        assert "latex_available" in scored_with["derivation"].components


class TestDiversity:
    def test_a_strategy_already_used_is_not_chosen_again(self, db):
        concept = _concept(db)
        _state(db, concept, "understood")

        first = select_strategy(db, USER_ID, concept)
        _already_taught(db, concept, first.strategy)

        second = select_strategy(db, USER_ID, concept)
        assert second.strategy != first.strategy

    def test_consecutive_selections_change_family_not_just_name(self, db):
        # The sharper guarantee: "geometric_interpretation" after "intuition" is a weak change of
        # perspective (both intuitive). Diversity is enforced across families.
        concept = _concept(db)
        _state(db, concept, "understood")

        first = select_strategy(db, USER_ID, concept)
        _already_taught(db, concept, first.strategy)
        second = select_strategy(db, USER_ID, concept)

        assert get_strategy(second.strategy).family != get_strategy(first.strategy).family

    def test_five_skips_yield_five_distinct_ways_of_thinking(self, db):
        # OPUS.md's worked example: intuition -> derivation -> worked example -> misconception ->
        # application. The exact names are the selector's business; that all five differ is not.
        concept = _concept(db)
        _state(db, concept, "understood")

        chosen = []
        for _ in range(5):
            selection = select_strategy(db, USER_ID, concept)
            assert selection is not None, "ran out of angles after only %d" % len(chosen)
            chosen.append(selection.strategy)
            _already_taught(db, concept, selection.strategy)

        assert len(set(chosen)) == 5, f"repeated a strategy across five skips: {chosen}"
        families = [get_strategy(name).family for name in chosen]
        assert len(set(families)) >= 4, f"five skips only spanned {len(set(families))} ways of thinking: {families}"

    def test_explicit_exclusion_is_honoured(self, db):
        concept = _concept(db)
        _state(db, concept, "understood")

        baseline = select_strategy(db, USER_ID, concept)
        excluded = select_strategy(db, USER_ID, concept, exclude={baseline.strategy})

        assert excluded.strategy != baseline.strategy

    def test_returns_none_only_when_every_angle_is_exhausted(self, db):
        concept = _concept(db, node_type="concept", latex=None)

        exhausted = select_strategy(db, USER_ID, concept, exclude={s.name for s in STRATEGIES})
        assert exhausted is None


class TestDeterminism:
    def test_identical_inputs_always_produce_the_identical_choice(self, db):
        # Milestone 2's determinism requirement, extended to the strategy layer: no randomness,
        # ever — the choice must be a function of the concept and the student, nothing else.
        concept = _concept(db)
        _state(db, concept, "understood")

        choices = {select_strategy(db, USER_ID, concept).strategy for _ in range(10)}
        assert len(choices) == 1

    def test_the_score_breakdown_is_visible_not_hidden(self, db):
        concept = _concept(db)
        _state(db, concept, "understood")

        selection = select_strategy(db, USER_ID, concept)
        assert selection.components
        assert selection.score == pytest.approx(sum(selection.components.values()))
        assert selection.considered == len(STRATEGIES)
