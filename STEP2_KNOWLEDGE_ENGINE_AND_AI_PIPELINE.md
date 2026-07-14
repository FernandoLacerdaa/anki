# STEP 2 — KNOWLEDGE ENGINE & AI PIPELINE

## ROLE

Continue from the approved architecture.

Assume all infrastructure from Step 1 has already been implemented.

Do NOT redesign the backend.

Do NOT redesign deployment.

Do NOT redesign FastAPI.

Do NOT redesign the Wear OS app.

Your focus is now the intelligence layer.

The goal of this phase is to design the system that transforms raw educational material into structured knowledge capable of teaching a human being.

This phase is the heart of the project.

Do NOT write production code.

Produce design documents, specifications, interfaces and architectural decisions.

Implementation will only begin after this phase is approved.

---

# OBJECTIVE

Design the complete Knowledge Engine.

This engine should transform:

PDFs

Books

Lecture notes

Slides

Exam lists

Handwritten notes

Images

into a structured representation of knowledge that can later be used by the Teacher Agent.

The output should not be flashcards.

The output should be knowledge.

---

# PHASE 1 — KNOWLEDGE ONTOLOGY

Design a complete ontology.

First answer:

What exists inside this learning system?

Define every node type.

Possible examples:

Concept

Formula

Theorem

Definition

Proof

Algorithm

Example

Counterexample

Application

Misconception

Historical fact

Mental model

Analogy

Visualization

Question

Challenge

Research topic

Programming implementation

Industry application

Dataset

Paper

Course

Book

Professor note

Exercise

Do not limit yourself to this list.

Create the ontology from first principles.

---

For each node type specify:

Purpose

Required fields

Optional fields

Metadata

Relationships

Examples

Validation rules

Lifecycle

---

# PHASE 2 — RELATIONSHIPS

Design every edge type.

Examples:

requires

derived_from

generalizes

specializes

proves

motivated_by

explains

implements

visualized_by

used_in

contradicts

often_confused_with

historically_precedes

application_of

depends_on

Compare

Replace

Supports

Challenge

etc.

For every relationship define:

meaning

direction

constraints

examples

---

# PHASE 3 — KNOWLEDGE EXTRACTION PIPELINE

Design the complete ingestion pipeline.

Document

↓

OCR

↓

Cleaning

↓

Chunking

↓

Concept extraction

↓

Relationship extraction

↓

Entity resolution

↓

Duplicate detection

↓

Graph insertion

↓

Quality verification

↓

Teacher content generation

↓

Persistence

Every stage must have clearly defined inputs and outputs.

---

# PHASE 4 — LLM AGENTS

Design specialized AI agents.

At minimum consider:

Document Agent

Concept Extraction Agent

Knowledge Graph Agent

Teacher Agent

Question Generator

Insight Generator

Connection Discovery Agent

Analogy Generator

Misconception Detector

Research Agent

Memory Manager

Critique whether these agents should exist.

Merge them if appropriate.

Split them if necessary.

For every agent specify:

Mission

Inputs

Outputs

Prompt strategy

Structured outputs

Failure modes

Evaluation metrics

Tools

Model requirements

---

# PHASE 5 — STRUCTURED OUTPUTS

No free-form text should flow through the pipeline.

Every LLM response should conform to schemas.

Design every schema.

For example:

Concept

Insight

Question

Analogy

Application

Misconception

Challenge

Visualization

Historical note

Learning objective

Connection

etc.

Produce JSON schemas.

---

# PHASE 6 — TEACHER AGENT

This is the soul of the project.

The Teacher Agent must never behave like ChatGPT.

It should behave like an exceptional university professor.

Every generated explanation should maximize:

Insight

Understanding

Curiosity

Transfer learning

Pattern recognition

Conceptual compression

Never maximize verbosity.

Design:

Teaching philosophy

Response templates

Depth levels

Socratic questioning

Use of analogies

Progressive disclosure

How misconceptions are corrected

How connections are introduced

How curiosity is generated

---

# PHASE 7 — STUDENT MODEL

Design the complete learner representation.

The model should estimate:

Mastery

Confidence

Retention

Difficulty

Misconceptions

Knowledge gaps

Learning velocity

Curiosity

Concept confusion

Transfer ability

Mental model maturity

Explain how these evolve over time.

---

# PHASE 8 — NOTIFICATION ENGINE

The watch should never randomly display content.

Design the decision engine.

How does the AI decide between:

Question

Insight

Connection

Reminder

Challenge

Analogy

Curiosity

Historical note

Research idea

Real-world application

Should timing matter?

Should novelty matter?

Should fatigue matter?

Should current study topics matter?

Design the scoring function.

---

# PHASE 9 — EVALUATION

How do we know the AI is producing good educational content?

Design evaluation metrics.

Examples:

Concept coverage

Novel insight rate

Educational depth

Hallucination rate

Duplicate rate

Connection quality

Misconception detection

Learning effectiveness

User engagement

Curiosity generation

Transfer learning improvement

Invent better metrics if needed.

---

# PHASE 10 — IMPLEMENTATION PLAN

Only after every design decision is complete:

Generate an implementation roadmap.

Break everything into milestones.

Every milestone should produce working software.

Each milestone should be independently testable.

Dependencies between milestones should be explicit.

Do NOT generate production code.

The next document (Step 3) will implement only the first milestone.

---

# IMPORTANT

Challenge every design.

Prefer elegant systems over complex systems.

Do not add AI where deterministic algorithms are better.

Use LLMs only where reasoning or semantic understanding is required.

The intelligence of this project should come from the architecture, not from giant prompts.

Whenever uncertain, redesign rather than assume.

The final output of this phase should become the canonical specification for every AI component in the project.