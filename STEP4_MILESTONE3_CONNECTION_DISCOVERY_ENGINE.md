# STEP 4 — MILESTONE 3
# Connection Discovery Engine

Continue from the approved Intelligence Layer design.

Continue from Milestones 1 and 2.

Do not redesign previous architecture.

Treat every previous document as canonical.

Your objective is to implement the Connection Discovery Engine.

This milestone is one of the core differentiators of the product.

The system should actively discover educational relationships that the student has probably not noticed.

This is not retrieval.

This is not summarization.

This is not flashcard generation.

It is knowledge synthesis.

---

# OBJECTIVE

Given:

Knowledge Graph

Student Model

Previously generated insights

Review history

Uploaded documents

The engine should continuously search for meaningful educational connections.

The output should be opportunities for learning.

Not finished explanations.

The Teacher Agent will later transform those opportunities into educational content.

---

# TYPES OF CONNECTIONS

Support multiple categories.

At minimum:

Concept → Concept

Formula → Formula

Algorithm → Algorithm

Course → Course

Mathematics → Machine Learning

Statistics → Optimization

Programming → Mathematics

Historical evolution

Prerequisite chains

Real-world applications

Interview relevance

Research relevance

Common misconceptions

Equivalent formulations

Generalization

Specialization

Duality

Pattern similarity

Shared assumptions

Different interpretations

The architecture must allow adding new connection types without redesign.

---

# DISCOVERY PIPELINE

Design and implement a deterministic pipeline.

Example:

Knowledge Graph

↓

Candidate Pair Generation

↓

Graph-based Filtering

↓

Similarity Search

↓

Structural Pattern Detection

↓

Connection Opportunity Ranking

↓

Teacher Queue

Every stage should expose metrics.

Every stage should be independently testable.

---

# CANDIDATE GENERATION

Generate possible connections using deterministic algorithms.

Examples:

Graph neighborhood

Shared prerequisites

Shared descendants

Shared mathematical structures

Embedding similarity

Community detection

Centrality

Shortest paths

Concept overlap

Document overlap

Review history

Avoid brute force comparisons.

Design for scalability.

---

# EMBEDDING SEARCH

Use embeddings only for semantic similarity.

The embedding layer must remain provider-independent.

Do not hardcode any embedding provider.

Support future replacement.

Store embedding metadata.

Cache aggressively.

---

# CONNECTION SCORING

Every discovered connection receives a score.

Possible components:

Educational value

Novelty

Transfer learning potential

Surprise

Conceptual distance

Graph distance

Student readiness

Prerequisite completeness

Current curiosity

Future usefulness

Explain every component.

Every score must be explainable.

---

# LLM USAGE

The LLM must NOT search for candidates.

The LLM is only used after deterministic ranking.

Pipeline:

Algorithms

↓

Top candidate

↓

LLM validation

↓

Structured output

↓

Teacher Queue

The LLM validates and enriches.

It never replaces deterministic search.

---

# OUTPUT SCHEMA

Each opportunity should contain:

Connection ID

Concept A

Concept B

Connection Type

Evidence

Confidence

Educational Value

Transfer Potential

Prerequisites

Suggested Teaching Angle

Difficulty

Estimated Learning Gain

Explainability

Everything must validate against schemas.

No free-form responses.

---

# API

Expose endpoints such as:

GET /connections/discover

GET /connections/{id}

GET /connections/pending

POST /connections/{id}/approve

The API should expose opportunities, not generated lessons.

---

# TESTS

Create deterministic tests for:

Candidate generation

Ranking

Filtering

Embedding lookup

Caching

Deduplication

Graph traversal

Explainability

Scoring stability

Repeated execution must produce identical outputs.

---

# PERFORMANCE

Avoid O(N²) scans.

Use graph algorithms.

Use vector search.

Use batching.

Cache expensive operations.

Measure latency.

Log every stage.

---

# DOCUMENTATION

Update README.

Document:

Discovery pipeline

Scoring

Algorithms

Current limitations

Future improvements

Known tradeoffs

---

# IMPLEMENTATION CONSTRAINTS

Do not implement:

Teacher generation

Notifications

Wear OS

Student model changes

Scheduler changes

The milestone finishes when the backend can reliably discover high-value educational connections and expose them through APIs.

Generation of explanations remains outside the scope of this milestone.