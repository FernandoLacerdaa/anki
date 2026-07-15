"""The teaching-strategy registry.

Before this existed, the Teacher Agent was handed a concept and asked to teach it, choosing its
own blocks freely on every call. That produces good individual explanations and a bad *sequence*
of them: nothing stops the model from reaching for intuition-then-analogy-then-application every
time, so a student who presses Skip four times gets four rewordings of one idea rather than four
genuinely different ways of thinking.

A strategy is a commitment to a way of understanding, made BEFORE any content is generated, and
recorded afterwards so the next choice can be different (see strategy_selector.py). Each entry
declares the conditions under which it is a coherent thing to do at all: a proof sketch aimed at
a student who has never seen the theorem teaches nothing, and a derivation of a prose concept
with no mathematics behind it is not a derivation.

`family` groups strategies by the *kind* of thinking they demand. Diversity is enforced across
families, not just across strategy names — "geometric interpretation" after "intuition" is a much
weaker change of perspective than "geometric interpretation" after "hidden assumption".
"""

from dataclasses import dataclass, field

from app.pipeline.extraction.schemas import MATHEMATICAL_NODE_TYPES
from app.pipeline.student_model.knowledge_state import state_ordinal

# Kinds of thinking. Two strategies in the same family are near-substitutes for each other from
# the student's point of view, however different their prompts look.
FAMILIES = ["intuitive", "formal", "concrete", "motivational", "reinterpretation", "applied", "critical"]

_ALL_MATH = frozenset(MATHEMATICAL_NODE_TYPES)
_PROVABLE = frozenset({"theorem", "lemma", "proof"})
_EXECUTABLE = frozenset(MATHEMATICAL_NODE_TYPES | {"algorithm"})


@dataclass(frozen=True)
class Strategy:
    name: str
    family: str
    guidance: str
    # Node types this strategy can coherently be applied to. Empty = any node type.
    node_types: frozenset[str] = field(default_factory=frozenset)
    # Minimum knowledge state, as an ordinal on STATE_ORDER. A proof sketch presented to someone
    # who cannot yet recall the statement is not a hard lesson, it is an incoherent one.
    min_state: str = "unknown"
    requires_misconception: bool = False
    requires_neighbor: bool = False
    # Whether the strategy leans on notation being present — used to prefer, never to require:
    # a formula whose LaTeX failed to transcribe can still be motivated in words.
    prefers_latex: bool = False

    @property
    def is_math_native(self) -> bool:
        return bool(self.node_types) and self.node_types <= _EXECUTABLE

    def applies_to_node_type(self, node_type: str) -> bool:
        return not self.node_types or node_type in self.node_types

    def applies_to_state(self, knowledge_state: str) -> bool:
        return state_ordinal(knowledge_state) >= state_ordinal(self.min_state)


STRATEGIES: list[Strategy] = [
    Strategy(
        name="intuition",
        family="intuitive",
        guidance=(
            "Reveal the hidden intuition. Say the thing an expert understands but textbooks leave "
            "unwritten — the mental picture that makes the formal statement feel inevitable rather "
            "than arbitrary. Do not restate the definition."
        ),
    ),
    Strategy(
        name="analogy",
        family="intuitive",
        guidance=(
            "Give one precise analogy that preserves the actual structure — the mapping must hold "
            "where it matters. State plainly where the analogy breaks down; an analogy whose limits "
            "are unstated teaches a misconception."
        ),
    ),
    Strategy(
        name="geometric_interpretation",
        family="intuitive",
        node_types=_ALL_MATH,
        guidance=(
            "Explain what this means geometrically — as a picture in a space: projections, "
            "distances, angles, volumes, directions of steepest change. Describe the picture "
            "precisely enough that the student can draw it from your words alone."
        ),
        prefers_latex=True,
    ),
    Strategy(
        name="derivation",
        family="formal",
        node_types=_ALL_MATH,
        min_state="recognized",
        guidance=(
            "Derive it, step by step. Every step must be one the student could have taken; state "
            "the justification for each. The goal is not the result — the student already has the "
            "result — it is to show WHY the expression has the structure it has, so that the final "
            "line reads as forced rather than announced."
        ),
        prefers_latex=True,
    ),
    Strategy(
        name="proof_sketch",
        family="formal",
        node_types=_PROVABLE,
        min_state="recallable",
        guidance=(
            "Sketch the proof — the architecture, not the epsilon-management. Which idea does the "
            "whole argument turn on? Where is the difficulty actually concentrated? A student who "
            "reads this should be able to reconstruct the full proof's shape, and should know "
            "which single step they would have to work hardest to fill in."
        ),
    ),
    Strategy(
        name="worked_example",
        family="concrete",
        node_types=_EXECUTABLE,
        min_state="recognized",
        guidance=(
            "Work one small, representative example all the way through, with real numbers. Choose "
            "the example so that it exposes the core mechanism — not the easiest case, the most "
            "revealing one. Show the arithmetic; a worked example that skips the working is a "
            "statement of a result."
        ),
        prefers_latex=True,
    ),
    Strategy(
        name="mathematical_motivation",
        family="motivational",
        node_types=_ALL_MATH,
        guidance=(
            "Explain why this mathematical object has THIS form and not another. What would break "
            "if a term were dropped, a square were an absolute value, a constraint were relaxed? "
            "Motivate the structure by showing what the obvious alternatives get wrong."
        ),
        prefers_latex=True,
    ),
    Strategy(
        name="historical_motivation",
        family="motivational",
        guidance=(
            "Explain the problem this was invented to solve, and what people did before it existed. "
            "History is only worth spending the student's attention on when it explains the shape "
            "of the idea — anecdote for its own sake is not teaching."
        ),
    ),
    Strategy(
        name="probabilistic_interpretation",
        family="reinterpretation",
        node_types=_ALL_MATH,
        min_state="recognized",
        guidance=(
            "Reinterpret this probabilistically. What is the random variable, what is being "
            "assumed about its distribution, and what does the expression compute in those terms? "
            "Deterministic objects frequently have a probabilistic reading that explains a term "
            "that otherwise looks arbitrary."
        ),
        prefers_latex=True,
    ),
    Strategy(
        name="optimization_perspective",
        family="reinterpretation",
        node_types=_ALL_MATH,
        min_state="recognized",
        guidance=(
            "Frame this as an optimization. What is being minimized or maximized, over what, "
            "subject to what? Naming the objective and the feasible set often reveals that a "
            "formula is the solution to a question the student did not realize was being asked."
        ),
        prefers_latex=True,
    ),
    Strategy(
        name="algorithmic_perspective",
        family="reinterpretation",
        node_types=_EXECUTABLE,
        min_state="recognized",
        guidance=(
            "Turn the mathematics into a procedure: what would a machine actually compute, in what "
            "order, and at what cost? Give the complexity, and name the step that dominates it. "
            "Where the naive reading of the formula would be computationally wasteful or "
            "numerically unstable, say so — that gap is the lesson."
        ),
    ),
    Strategy(
        name="engineering_application",
        family="applied",
        guidance=(
            "Show this doing real work in a real system — a specific one, with the specific "
            "consequence of getting it wrong. Generic gestures at importance ('widely used in "
            "industry') teach nothing and are forbidden."
        ),
    ),
    Strategy(
        name="research_connection",
        family="applied",
        min_state="understood",
        guidance=(
            "Connect this to where the field is actually moving: what open question does it bear "
            "on, what does it fail to capture, what replaced or extended it. Be concrete about the "
            "limitation that motivated the extension."
        ),
    ),
    Strategy(
        name="interview_insight",
        family="applied",
        min_state="recallable",
        guidance=(
            "Teach the thing that separates someone who has memorized this from someone who "
            "understands it — the question that looks simple and exposes the difference, and what "
            "the shallow answer gets wrong."
        ),
    ),
    Strategy(
        name="conceptual_comparison",
        family="critical",
        requires_neighbor=True,
        min_state="recognized",
        guidance=(
            "Compare this against the neighbouring idea it is most often confused with. Give the "
            "single sharpest discriminating question — the one whose answer differs between them — "
            "rather than a list of surface differences."
        ),
    ),
    Strategy(
        name="misconception_correction",
        family="critical",
        requires_misconception=True,
        guidance=(
            "The student has an unresolved misconception here. Name the wrong belief explicitly, "
            "explain why it is so tempting (it must be — they arrived at it honestly), then give "
            "the case that breaks it. Do not soften it into a general re-explanation; a "
            "misconception survives being taught around and dies only when it is contradicted."
        ),
    ),
    Strategy(
        name="hidden_assumption",
        family="critical",
        guidance=(
            "Surface the assumption this quietly rests on — the one that is almost never stated, "
            "and that the student is therefore carrying without knowing it. Then show precisely "
            "what fails when it does not hold. This is frequently the most valuable thing that can "
            "be said about a result."
        ),
    ),
    Strategy(
        name="surprising_consequence",
        family="critical",
        min_state="recognized",
        guidance=(
            "Follow this to a conclusion the student would not expect and might refuse to believe "
            "at first — then show why it is nonetheless forced. The surprise must be genuine and "
            "must be a real consequence, not a curiosity bolted on."
        ),
    ),
]

STRATEGY_NAMES = [strategy.name for strategy in STRATEGIES]
_BY_NAME = {strategy.name: strategy for strategy in STRATEGIES}


def get_strategy(name: str) -> Strategy | None:
    return _BY_NAME.get(name)
