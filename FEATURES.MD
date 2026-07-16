# PRODUCT EVOLUTION
## From Insight Generation to Teaching Opportunities

# ROLE

You are joining an existing project that already has a mature architecture and a stable implementation.

The backend is working.

The ingestion pipeline is working.

The Knowledge Graph is working.

The Student Model is working.

The Learning Orchestrator is working.

The Teacher Agent is working.

The project has extensive automated tests.

Your job is NOT to redesign the project.

Your job is to evolve it.

Think like a Principal AI Research Engineer reviewing a production-ready educational system.

Preserve the existing architecture whenever possible.

Avoid unnecessary rewrites.

Improve educational quality instead of increasing feature count.

---

# IMPORTANT PHILOSOPHICAL CHANGE

The project should no longer revolve around "Insights."

That abstraction is too restrictive.

The purpose of the system is not to generate insights.

The purpose of the system is to teach.

From this point forward, the fundamental educational unit of the application becomes a:

**Teaching Opportunity**

Every interaction with the student should be treated as a teaching opportunity.

An insight is only one possible type.

A teaching opportunity may instead be:

- an intuition
- a mathematical derivation
- a proof sketch
- a worked example
- a Socratic question
- a misconception correction
- a visualization
- a geometric interpretation
- a probabilistic interpretation
- an optimization perspective
- a programming implementation
- a historical motivation
- a research connection
- an engineering application
- an interview insight
- a comparison with another method
- a hidden assumption
- a limitation
- a failure case
- an elegant analogy
- a representative exercise
- a challenge
- a real-world application
- a conceptual bridge
- a surprising consequence

The Teacher Agent should always choose whichever teaching opportunity maximizes understanding.

Never default to an "insight."

---

# REPLACE CROSS-DOCUMENT CONNECTIONS

After reviewing the current implementation, one architectural decision should change.

The existing Connection Discovery Engine searches for relationships between uploaded documents.

While technically interesting, this is not the educational behavior we want.

As more documents are uploaded, this increasingly creates weak, forced, or artificial relationships.

That is not how an excellent professor teaches.

An outstanding professor expands the current lesson using their own expertise.

They do not search through every notebook the student has ever written.

Therefore:

Replace the philosophy of:

"Connect uploaded documents"

with

"Expand the student's understanding of the current document."

The uploaded document defines the context.

The LLM contributes expertise.

The educational value should come from deep subject knowledge, not from accidental overlap between PDFs.

Cross-document references should become extremely rare.

Only use them when there is overwhelming educational value.

Otherwise ignore previous documents completely.

---

# KNOWLEDGE EXPANSION ENGINE

Refactor the existing Connection Discovery Engine into a Knowledge Expansion Engine.

Its purpose is to continuously ask:

"What valuable knowledge surrounding this topic would an outstanding professor naturally teach that is NOT explicitly written in these notes?"

The engine should search for opportunities such as:

- hidden intuition

- mathematical motivation

- derivations

- proof ideas

- assumptions

- equivalent formulations

- historical context

- engineering applications

- research relevance

- interview relevance

- optimization perspective

- geometric intuition

- probabilistic intuition

- computational interpretation

- limitations

- failure modes

- representative examples

- visualization ideas

- implementation ideas

- surprising consequences

- deeper abstractions

The objective is not variety for its own sake.

The objective is educational value.

---

# MATHEMATICS AS A FIRST-CLASS CITIZEN

The system should treat mathematical reasoning as one of its strongest capabilities.

Improve the pipeline so mathematical content receives the same importance as textual content.

Whenever possible preserve:

LaTeX

mathematical notation

equations

matrices

integrals

summations

optimization objectives

proofs

derivations

algorithms

The system should understand mathematical structure instead of flattening formulas into plain text.

Formulae should become first-class objects inside the Knowledge Graph.

Examples include:

Formula

Theorem

Lemma

Definition

Proof

Derivation

Optimization Objective

Algorithm

Relationships between mathematical objects should also be represented.

Examples:

derives_from

generalizes

special_case_of

equivalent_to

depends_on

approximates

assumes

The Teacher Agent should be capable of reasoning about these structures.

---

# IMPROVE THE TEACHER AGENT

The Teacher Agent should no longer immediately generate content.

Instead it should reason first:

"What is the single best way to teach THIS concept to THIS student at THIS moment?"

Only after selecting the teaching strategy should generation begin.

Possible strategies include:

Intuition

Derivation

Worked Example

Mini Proof

Visualization

Misconception

Historical Story

Programming Example

Real-world Application

Interview Perspective

Research Perspective

Challenge

Reflection

Comparison

Mathematical Motivation

Geometric Interpretation

Optimization Interpretation

Probabilistic Interpretation

The selected strategy should depend on the concept.

Never on randomness.

---

# SKIP EXPERIENCE

The Skip button should become a core educational feature.

When the student presses Skip, the system should NOT regenerate another version of the same explanation.

Instead, it should generate a different Teaching Opportunity.

For example:

Current:
Mathematical intuition

↓

Skip

Worked example

↓

Skip

Formula derivation

↓

Skip

Programming implementation

↓

Skip

Research implication

↓

Skip

Representative exercise

↓

Skip

Historical motivation

The student should feel as if they asked a professor:

"Can you explain it in another way?"

Every Skip should produce a genuinely different perspective.

Never repeat the same teaching strategy until all meaningful opportunities have been exhausted.

---

# QUALITY OF GENERATED CONTENT

Every Teaching Opportunity should satisfy these principles:

It must teach something that is NOT obvious from the uploaded material.

It must be specific.

It must be technically correct.

It must increase long-term understanding.

It must avoid generic educational language.

If the generated content could reasonably apply to dozens of unrelated concepts, it is too generic.

Prefer depth over breadth.

Prefer one powerful idea over five shallow observations.

If no genuinely interesting conceptual insight exists,

prefer:

- deriving a formula,

- explaining the mathematical structure,

- proving a useful identity,

- solving a representative exercise,

or

- exposing hidden assumptions.

Those are almost always more valuable than generic commentary.

---

# IMPLEMENTATION

Reuse as much of the existing architecture as possible.

Preserve APIs whenever practical.

Maintain deterministic orchestration.

Maintain provider abstraction.

Maintain test coverage.

Add tests for every new behavior.

Document every architectural change.

Avoid unnecessary complexity.

---

# FINAL OBJECTIVE

When the project is complete, it should no longer feel like:

"An AI that summarizes study material."

Nor:

"An AI that generates educational insights."

It should feel like:

"A world-class professor that continuously chooses the best possible way to teach the current topic."

The uploaded document provides the context.

The AI provides the expertise.

Every interaction should leave the student with a deeper mental model than they had before opening the app.