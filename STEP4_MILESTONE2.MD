# STEP 4 — MILESTONE 2
# Learning Orchestrator & Educational Scoring Engine

Continue from the approved Intelligence Layer design and the completed Milestone 1.

Do not redesign any architecture.

Treat the design document as the canonical specification.

Your objective is to implement ONLY Milestone 2.

## Goal

The system must now answer:

"Given the student's current state and the available educational opportunities, which single item should be shown next?"

This milestone should not generate content.

It should only decide WHAT should be shown.

Generation remains the Teacher Agent's responsibility.

---

## Implement

Implement the Educational Scoring Function exactly as designed.

Every candidate educational item should receive a score.

The score should combine:

- Expected learning gain
- Novelty
- Retention benefit
- Transfer potential
- Connection potential
- Curiosity
- Cognitive load
- Current mastery
- Time since last interaction
- Knowledge state
- Concept maturity

Keep every component independently testable.

Avoid hidden weights.

Every contribution should be explainable.

---

## Candidate Generation

Implement deterministic candidate generation.

Possible candidates include:

- Review
- New concept
- Insight
- Connection
- Analogy
- Challenge
- Misconception correction

Candidate generation should use:

Knowledge Graph

Review State

Student Model

Recent activity

Current study context

No LLM should participate.

---

## Learning Orchestrator

Implement the orchestrator.

Inputs:

- Student model
- Review state
- Knowledge graph
- Candidate list
- Current time

Outputs:

- Selected candidate
- Score
- Explanation
- Metadata

The orchestrator should expose a clean interface.

No educational text should be generated here.

---

## Explainability

Every decision must include a structured explanation.

Example:

"This concept was selected because:

- forgetting probability is high
- transfer potential is high
- curiosity score is high
- cognitive load is acceptable"

This explanation should be machine-readable.

---

## API

Expose endpoints such as:

GET /learning/next

GET /learning/candidates

GET /learning/explanation

The responses should be fully structured.

---

## Tests

Add deterministic tests for:

- scoring
- candidate generation
- orchestrator decisions
- edge cases
- explainability

Mock every dependency when appropriate.

The same inputs must always produce the same outputs.

---

## Constraints

No Wear OS.

No notifications.

No Teacher Agent generation.

No LLM decision making.

The milestone ends when the backend can reliably decide the next educational action for any student.