# PRODUCT EVOLUTION REVIEW
## Elevating the AI Learning Companion to the Next Level

# ROLE

You are not starting a new project.

You are joining an existing, well-architected codebase as a Principal Software Engineer, Principal AI Research Engineer, and Staff Product Engineer.

The project already has a mature architecture.

Your responsibility is **not** to redesign it.

Your responsibility is to elevate it.

Think of this as joining a startup that already has an excellent MVP and taking it from "very good" to "exceptional."

---

# CURRENT STATUS

The project already contains:

- A modular FastAPI backend
- Provider-agnostic LLM architecture
- OCR + document ingestion pipeline
- Knowledge Graph
- Concept extraction
- Teacher Agent
- Student Model
- Learning Orchestrator
- Connection Discovery Engine
- Notification Engine
- Dashboard
- Android/Wear OS scaffolding
- Deterministic scheduling
- Extensive automated tests
- Stable architecture

The backend architecture should be treated as a stable contract.

Do NOT redesign it unless there is a compelling architectural reason.

Assume every existing subsystem has extensive tests behind it.

Avoid unnecessary rewrites.

Prefer improving over replacing.

---

# PRIMARY OBJECTIVE

Improve the educational quality of the system.

Not the amount of AI.

Not the amount of code.

Not the amount of features.

Improve the actual learning experience.

Every modification should answer one question:

> "Will this make the student understand more deeply?"

If the answer is no,

do not implement it.

---

# TASK 1 — MATHEMATICAL UNDERSTANDING

This is the highest priority.

The current system extracts textual concepts well.

However, mathematical notation is still treated as secondary information.

The system should become mathematically aware.

This includes, but is not limited to:

- LaTeX equations
- equations embedded in PDFs
- scanned mathematical formulas
- derivations
- matrices
- summations
- integrals
- limits
- probability notation
- optimization objectives
- linear algebra notation
- statistical notation
- machine learning equations

The goal is NOT OCR alone.

The goal is understanding mathematical structure.

The pipeline should preserve mathematical expressions whenever possible instead of flattening them into plain text.

Concept extraction should recognize formulas as first-class educational objects.

Examples:

- Formula
- Theorem
- Lemma
- Definition
- Proof
- Derivation
- Optimization Objective
- Algorithm

The Knowledge Graph should be capable of representing mathematical relationships between these entities.

Examples:

A formula derives from another.

A theorem depends on a lemma.

A loss function is a special case of another objective.

A derivation introduces a hidden assumption.

A formula is equivalent to another under certain conditions.

The Teacher Agent should be able to reference formulas naturally.

More importantly,

the Teacher Agent should understand WHY the formula has its structure.

Not merely restate it.

---

# TASK 2 — BETTER TEACHING STRATEGIES

The current Teacher Agent is already good.

Make it significantly better.

The Teacher Agent should first decide:

"What is the best way to teach THIS concept?"

Only then generate content.

Possible teaching strategies include:

- intuition
- derivation
- worked example
- proof sketch
- misconception correction
- analogy
- mathematical motivation
- historical motivation
- geometric interpretation
- probabilistic interpretation
- optimization perspective
- algorithmic perspective
- engineering application
- research connection
- interview insight
- conceptual comparison
- hidden assumption
- surprising consequence

The chosen strategy should depend on the concept,

not randomness.

Avoid repeating the same strategy frequently.

Teaching variety improves learning.

---

# TASK 3 — MULTIPLE INSIGHTS

Currently,

each document produces one educational insight.

This is limiting.

Instead,

every processed document should become a collection of potential educational opportunities.

Examples:

Insight

Formula derivation

Worked example

Interesting proof idea

Common misconception

Historical note

Real-world application

Connection to another course

Challenge question

Visualization idea

Programming implementation

Research insight

Instead of showing only one,

store many.

The Learning Orchestrator can decide which one to deliver.

---

# TASK 4 — SKIP / NEXT INSIGHT

The user experience should become conversational.

When reading an educational insight,

the user should be able to press:

Skip

The system should immediately generate (or retrieve) another educational opportunity from the same document.

The next opportunity should be substantially different.

Never regenerate the same type of explanation repeatedly.

Example:

Insight #1

→ intuition

Skip

Insight #2

→ derivation

Skip

Insight #3

→ worked example

Skip

Insight #4

→ misconception

Skip

Insight #5

→ real-world application

The experience should feel like talking to a professor capable of explaining the same topic from many different perspectives.

The system should intelligently avoid repetition.

---

# TASK 5 — EDUCATIONAL DIVERSITY

Introduce explicit diversity.

The system should avoid repeatedly producing:

three analogies

or

three intuitions

or

three applications.

Instead,

maximize diversity of educational value.

Each educational opportunity should expose a different way of thinking.

---

# TASK 6 — MATHEMATICAL MICRO-LESSONS

One of the strongest additions.

Sometimes,

the best educational opportunity is not an explanation.

It is a tiny derivation.

Or a miniature proof.

Or a representative exercise.

Examples:

Derive Bayes Rule from conditional probability.

Derive the variance of a Bernoulli variable.

Show why PCA maximizes variance.

Show why the normal equations appear in least squares.

Show why gradient descent follows the negative gradient.

These should be short.

Focused.

Self-contained.

Designed to create understanding,

not solve homework.

---

# TASK 7 — QUALITY REVIEW

Review the existing implementation.

Search for opportunities to improve:

architecture

maintainability

performance

prompt quality

LLM usage

Knowledge Graph quality

Teacher Agent quality

API design

database schema

code organization

testing

documentation

Only recommend improvements that produce measurable value.

Avoid unnecessary complexity.

---

# TASK 8 — IMPLEMENTATION

Implement every improvement incrementally.

Never break the existing architecture.

Maintain compatibility with previous milestones.

Maintain deterministic behavior wherever possible.

Write tests.

Update documentation.

Preserve existing abstractions.

Do not duplicate business logic.

---

# SUCCESS CRITERIA

When this work is complete,

the project should feel less like:

"an AI that explains notes"

and more like:

"a world-class professor capable of teaching the same concept from multiple complementary perspectives."

The system should be equally comfortable discussing:

text,

mathematics,

proofs,

derivations,

algorithms,

and conceptual relationships.

The educational experience should become richer every time the user presses "Next."

That is the standard expected for this iteration.