# STEP 3 — FIRST VERTICAL SLICE IMPLEMENTATION

## ROLE

Continue from the approved Step 1 and Step 2 documents.

Do NOT redesign the architecture.

Do NOT redesign the ontology.

Treat those documents as immutable specifications.

Your job now is to begin implementation.

However, do NOT implement the whole system.

Instead, implement the smallest complete end-to-end feature that proves the architecture.

Think like a staff engineer.

Prefer a working vertical slice over many incomplete components.

---

# OBJECTIVE

Build the first complete educational pipeline.

The goal is:

A user uploads a document.

The system extracts knowledge.

The system stores structured knowledge.

The Teacher Agent generates one high-quality educational insight.

The backend exposes that insight through an API.

The system is testable.

Nothing else.

---

# THE VERTICAL SLICE

The pipeline should be:

Upload Document

↓

Extract Text

↓

Chunk

↓

Concept Extraction

↓

Knowledge Graph insertion

↓

Teacher Agent

↓

Generate ONE Insight

↓

Persist

↓

REST API

↓

Return Insight

End.

---

# IMPLEMENTATION PRINCIPLES

Do not implement future features.

Do not implement notifications.

Do not implement scheduling.

Do not implement Wear OS.

Do not implement spaced repetition.

Do not implement student modeling.

Focus entirely on making one educational insight flow through the entire system.

---

# OCR

Implement the abstraction.

Support:

PDF with embedded text.

Scanned PDF.

Image.

The architecture should allow switching providers.

---

# LLM INTEGRATION

Implement the provider abstraction designed in Step 1.

Support at least:

Claude

OpenAI

Mock provider

Every provider should implement the same interface.

---

# CONCEPT EXTRACTION

Implement the ontology from Step 2.

The output must be structured.

No free-form text.

Every extracted concept must validate against the schema.

---

# KNOWLEDGE GRAPH

Insert extracted nodes.

Insert relationships.

Prevent duplicates.

Implement deterministic merging.

---

# TEACHER AGENT

Implement ONLY one capability.

Generate one educational insight.

Not a summary.

Not a flashcard.

A genuine insight.

Example:

"This theorem becomes much easier to understand if viewed as..."

The response must follow the Teacher schema.

---

# DATABASE

Persist:

Document

Chunks

Concepts

Relationships

Teacher Insight

Processing status

---

# API

Expose endpoints:

POST /documents

GET /documents/{id}

GET /documents/{id}/concepts

GET /documents/{id}/insights

---

# TESTS

Write integration tests.

Mock the LLM.

Verify:

Upload works.

Extraction works.

Concepts stored.

Graph updated.

Insight generated.

API returns expected structure.

---

# OBSERVABILITY

Add:

Structured logging.

Timing.

Error handling.

Retries.

Metrics.

Every stage should be observable.

---

# DOCUMENTATION

Update README.

Explain:

How to run.

How to configure providers.

How to test.

Current limitations.

---

# IMPORTANT

Never sacrifice architecture for speed.

If a shortcut would violate the ontology or provider abstractions, reject it.

The goal of this step is not feature count.

The goal is proving that the architecture can successfully transform raw educational material into meaningful structured knowledge.

Every line of code should move us toward that vision.

When this vertical slice is complete, stop.

Do not continue implementing additional features.