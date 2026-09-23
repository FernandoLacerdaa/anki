# REMOVE CROSS-SUBJECT KNOWLEDGE GRAPH

## Independent Study Spaces with Subject-Specific Learning Paths

## ROLE

Act as a senior software architect, AI learning systems engineer, and product engineer working directly on the existing Wear OS AI Learning Companion project.

The current application has a knowledge-graph architecture that attempts to discover and connect concepts across uploaded documents.

**I no longer want this architecture.**

The fundamental product decision is:

> **Each Study Space represents an independent subject and must have its own concepts, structure, learning path, teaching opportunities, progress, and educational context.**

Do not try to connect unrelated subjects.

The goal of this task is to remove the cross-subject knowledge graph behavior cleanly and redesign the learning architecture around **independent subject-specific learning paths**.

---

# 1. CORE PRODUCT PRINCIPLE

The application should behave like a collection of independent courses/books/subjects.

For example:

* Linear Algebra
* Probability
* Machine Learning
* Economics
* Programming
* Statistics

must be treated as **separate Study Spaces**.

If the user uploads a Linear Algebra PDF and later uploads a Probability PDF, the system should NOT automatically attempt to connect them.

There should be:

```text
Study Space A
    ├── concepts
    ├── concepts relationships
    ├── learning progression
    ├── teaching opportunities
    ├── mastery
    ├── misconceptions
    └── history

Study Space B
    ├── concepts
    ├── concepts relationships
    ├── learning progression
    ├── teaching opportunities
    ├── mastery
    ├── misconceptions
    └── history
```

These spaces are independent.

The system may still understand relationships **inside a Study Space** when those relationships are explicitly supported by the source material.

---

# 2. IMPORTANT DISTINCTION

Do NOT interpret this task as:

> "Remove all graphs."

The important change is:

> **Remove the global/cross-document knowledge graph as a product concept.**

A Study Space may still have an internal concept structure if that improves learning.

For example:

```text
Study Space: Probability

Random Variables
       ↓
Expectation
       ↓
Variance
       ↓
Covariance
       ↓
Central Limit Theorem
```

This is useful because these concepts belong to the same subject.

But this should NOT become:

```text
Probability
      ↕
Linear Algebra
      ↕
Machine Learning
      ↕
Economics
```

unless the user explicitly asks for such a connection.

Cross-subject connections must never be automatically generated.

---

# 3. REMOVE CROSS-DOCUMENT CONNECTION DISCOVERY

Identify and remove or disable the existing functionality responsible for:

* cross-document concept matching
* cross-document similarity
* cross-document connection discovery
* global connection opportunities
* automatic connections between unrelated Study Spaces
* connection queues based on different uploaded documents
* LLM validation of cross-document relationships
* background jobs whose purpose is discovering cross-document relationships

This includes backend services, schemas, database tables, endpoints, scheduled jobs, scoring logic, prompts, tests, and UI that exist exclusively for this behavior.

Do not simply hide the feature in the UI.

Remove the unnecessary architecture where appropriate.

---

# 4. PRESERVE USEFUL WITHIN-SUBJECT STRUCTURE

Do not destroy useful concept relationships that belong naturally inside a single Study Space.

For each Study Space, the system may maintain:

* concepts
* prerequisites
* concept dependencies
* concept hierarchy
* source locations
* mathematical relationships
* definitions
* examples
* misconceptions
* mastery
* learning state
* teaching opportunities

All of these must be scoped to the Study Space.

Every relevant entity should have an explicit ownership relationship such as:

```text
study_space_id
```

or an equivalent isolation mechanism.

The system should make it structurally difficult to accidentally mix concepts from different Study Spaces.

---

# 5. STUDY SPACE IS NOW THE PRIMARY BOUNDARY

Refactor the architecture so that `StudySpace` becomes the fundamental learning boundary.

Conceptually:

```text
StudySpace
    ↓
Source Documents
    ↓
Concepts
    ↓
Prerequisites / Internal Relationships
    ↓
Student Model
    ↓
Learning Path
    ↓
Teaching Opportunities
    ↓
Review History
```

NOT:

```text
All Documents
    ↓
Global Knowledge Graph
    ↓
Global Connections
    ↓
Learning
```

The learning engine should always operate within the currently selected Study Space.

---

# 6. SUBJECT-SPECIFIC LEARNING PATH

Replace the idea of a global concept network with a **subject-specific learning path**.

The learning engine should answer questions such as:

* What should I learn next in this subject?
* What prerequisite am I missing?
* What concept is blocking progress?
* What concept should be reviewed?
* What is the next useful teaching opportunity?
* What should I derive or practice next?
* Which concepts are mastered?
* Which concepts are weak?
* What important material from this Study Space has not been learned yet?

The learning path should be generated from:

* the Study Space's source material
* concept structure
* prerequisites
* document order where useful
* semantic importance
* student mastery
* review history
* misconceptions
* learning objectives
* teaching opportunities

It should not depend on unrelated Study Spaces.

---

# 7. DOCUMENT ORDER SHOULD NOT NECESSARILY EQUAL LEARNING ORDER

Do not simply turn the PDF table of contents into a rigid curriculum.

The system should infer a useful learning progression.

For example, if a document contains:

```text
Chapter 1: Probability
Chapter 2: Random Variables
Chapter 3: Expectation
Chapter 4: Variance
Chapter 5: Limit Theorems
```

the learning path may follow that structure when appropriate.

But if the concept structure shows:

```text
Expectation
    requires
Random Variable
```

the system should respect that prerequisite relationship.

The goal is:

> **Understand the subject progressively, not merely read the document sequentially.**

---

# 8. STUDENT MODEL MUST BE STUDY-SPACE SCOPED

The existing student model must be reviewed carefully.

Mastery, confidence, curiosity, misconceptions, review history, learning state, and other adaptive signals should be associated with the relevant Study Space.

For example:

```text
Student
    ├── Study Space: Probability
    │      ├── mastery
    │      ├── reviews
    │      └── misconceptions
    │
    ├── Study Space: Linear Algebra
    │      ├── mastery
    │      ├── reviews
    │      └── misconceptions
    │
    └── Study Space: Machine Learning
           ├── mastery
           ├── reviews
           └── misconceptions
```

Do not allow mastery of a concept in one Study Space to silently affect another Study Space.

If some signals are genuinely global, explicitly justify them and keep them separate from subject knowledge.

---

# 9. TEACHER AGENT

The Teacher Agent should receive the current Study Space as its primary context.

Its context should prioritize:

1. current Study Space
2. relevant concepts within that Study Space
3. source material
4. prerequisite structure
5. student model for that Study Space
6. learning history
7. current learning opportunity
8. relevant external knowledge

It should NOT receive the entire user's knowledge base by default.

This is important for both:

* educational coherence
* performance

The Teacher Agent should not randomly introduce concepts from unrelated uploaded subjects.

---

# 10. EXTERNAL KNOWLEDGE IS DIFFERENT FROM CROSS-SUBJECT CONNECTIONS

Do not remove the ability of the Teacher Agent to go beyond the source material.

This remains an important feature.

For example, if the user is studying:

```text
Bayes' theorem
```

the system may introduce:

* a deeper mathematical derivation
* a real-world application
* historical motivation
* a research insight
* a practical interpretation
* an interesting consequence
* an example not present in the PDF

This is desirable.

However, it should not say:

> "This reminds me of a concept from the Machine Learning PDF you uploaded last week."

unless the user explicitly asks for cross-subject connections.

The distinction is:

```text
Study Space
    ↓
Source material
    ↓
AI's broader knowledge
    ↓
Deeper teaching
```

rather than:

```text
Study Space
    ↓
Search all uploaded subjects
    ↓
Force connections
```

---

# 11. CONNECTIONS WITHIN A STUDY SPACE

Within a single Study Space, connections should be meaningful and evidence-based.

Examples:

* prerequisite relationships
* mathematical derivations
* definitions leading to theorems
* theorem → consequence
* concept → example
* concept → application
* formula → interpretation
* method → assumption
* algorithm → complexity
* model → statistical assumption

Do not create connections merely because two concepts have similar embeddings.

A connection should have an educational reason.

Prefer:

> "Variance is defined using squared deviations, which explains why it penalizes larger deviations more strongly."

over:

> "Variance and covariance are semantically similar."

---

# 12. NO FORCED CONNECTIONS

The system must be comfortable with saying:

> There is no meaningful connection here.

Do not generate connections simply because the architecture expects a graph edge.

Do not optimize for:

* number of connections
* graph density
* concept coverage through relationships
* visually impressive graphs

Optimize for:

* learning usefulness
* correctness
* coherence
* subject progression
* depth of understanding

A smaller, accurate concept structure is better than a large graph full of weak relationships.

---

# 13. LEARNING OPPORTUNITIES

Teaching Opportunities should be generated within the current Study Space.

Examples:

```text
Derivation
Worked Example
Proof Sketch
Intuition
Misconception Correction
Representative Exercise
Mathematical Explanation
Real-World Application
Historical Motivation
Research Insight
Programming Implementation
Optimization Interpretation
Probabilistic Interpretation
Hidden Assumption
Counterexample
```

All should be grounded primarily in the current Study Space.

If external knowledge is used, it should deepen the current subject rather than switch subjects.

---

# 14. SKIP BEHAVIOR

The existing Skip behavior should remain.

When the user selects:

> Skip

it means:

> "Teach me this differently."

It should generate or retrieve another teaching opportunity for the same subject/concept.

For example:

```text
Derivation
↓ Skip

Intuition
↓ Skip

Worked Example
↓ Skip

Counterexample
↓ Skip

Real-world application
```

Do not interpret Skip as:

> "Find another subject."

---

# 15. STUDY SPACE ISOLATION

Audit all APIs and services for accidental cross-space behavior.

For example:

```text
GET /study-spaces/{id}/concepts
GET /study-spaces/{id}/learning-path
GET /study-spaces/{id}/progress
GET /study-spaces/{id}/opportunities
GET /study-spaces/{id}/reviews
```

should only operate on the specified Study Space.

Avoid APIs that implicitly operate over:

```text
all documents
all concepts
all connections
```

unless they are truly global application metadata.

---

# 16. DATABASE MIGRATION

Inspect the existing database schema.

Determine:

* which tables are exclusively related to cross-document connections
* which tables can be simplified
* which tables need `study_space_id`
* which foreign keys currently allow cross-space relationships
* which indexes should be changed
* which orphaned records may exist
* which migrations are required

Create proper Alembic migrations.

Do not destroy existing user data unnecessarily.

Where data belongs clearly to a Study Space, preserve it.

Where data exists only to support the removed cross-document connection system, migrate or remove it cleanly.

---

# 17. API CLEANUP

Audit every backend endpoint.

Remove endpoints whose only purpose is cross-document connection discovery.

Update remaining endpoints to use Study Space scoping.

Examples of behavior that should disappear:

```text
discover connections across all documents
approve cross-document connection
reject cross-document connection
global connection queue
```

The API should instead emphasize:

```text
study space
concepts
learning path
progress
teaching opportunities
reviews
```

---

# 18. SCHEDULER / BACKGROUND JOBS

Audit APScheduler and background jobs.

Remove jobs that exist exclusively to:

* discover cross-document relationships
* validate cross-document connections
* populate global connection queues
* continuously search unrelated subjects for connections

Keep jobs that provide genuine value to the current Study Space, such as:

* generating teaching opportunities
* preparing upcoming learning content
* review scheduling
* document processing
* concept extraction
* cleanup
* notifications

Make sure background jobs always know which Study Space they belong to.

---

# 19. PERFORMANCE

This architectural change should also improve performance.

Avoid loading:

```text
all documents
all concepts
all embeddings
all graph edges
```

when the user is studying one Study Space.

Use scoped queries.

The system should load:

```text
current Study Space
    ↓
relevant concepts
    ↓
relevant learning state
    ↓
relevant opportunities
```

This should reduce:

* database work
* embedding comparisons
* LLM context size
* memory usage
* network payloads
* latency

Performance is a first-class requirement.

---

# 20. WEAR OS UX

The Wear OS app should reflect this architecture.

The Library screen should show independent Study Spaces.

Example:

```text
MY STUDY SPACES

Probability
Statistics
Linear Algebra
Machine Learning
```

Selecting:

```text
Probability
```

must enter a Probability-specific environment.

Everything shown afterward should belong to Probability.

The user should always understand which Study Space they are currently studying.

Do not show a global concept graph.

Do not show a global "connections" feed.

Do not mix concepts from different subjects.

---

# 21. STUDY SPACE HOME

Each Study Space should have its own compact overview:

```text
Probability

Progress        42%
Concepts        38
Next            Expectation
```

Potential additional information:

* current learning objective
* concepts mastered
* concepts needing review
* current teaching opportunity
* recent progress

Keep it concise and Wear OS appropriate.

---

# 22. REMOVE GLOBAL GRAPH UI

If the current Wear OS application contains:

* graph visualization
* connection cards
* cross-document connection screens
* connection approval/rejection UI
* global concept exploration

remove them if they depend on the deprecated architecture.

Do not replace them with another complicated visualization just because the old graph existed.

The user's primary experience should be:

```text
Choose subject
↓
Learn
↓
Understand
↓
Practice
↓
Review
↓
Progress
```

---

# 23. ARCHITECTURAL TARGET

The final architecture should conceptually resemble:

```text
                    USER
                     │
                     ▼
              ┌──────────────┐
              │ Study Spaces │
              └──────┬───────┘
                     │
       ┌─────────────┼─────────────┐
       ▼             ▼             ▼
   Probability   Linear Algebra   ML
       │             │             │
       ▼             ▼             ▼
   Documents      Documents      Documents
       │             │             │
       ▼             ▼             ▼
   Concepts       Concepts       Concepts
       │             │             │
       ▼             ▼             ▼
 Learning Path  Learning Path  Learning Path
       │             │             │
       ▼             ▼             ▼
 Teaching Ops   Teaching Ops   Teaching Ops
       │             │             │
       ▼             ▼             ▼
   Progress       Progress       Progress
```

There should be **no mandatory global graph connecting the three branches**.

---

# 24. CODE QUALITY

Do not perform a superficial deletion.

Trace dependencies through the entire project.

Inspect:

* models
* schemas
* services
* repositories
* APIs
* background jobs
* scheduler
* prompts
* LLM context builders
* scoring
* tests
* migrations
* Wear OS ViewModels
* repositories
* navigation
* UI
* state management

Remove obsolete abstractions instead of leaving dead code behind.

Do not preserve architectural complexity merely because it already exists.

---

# 25. TESTING

Update the test suite to reflect the new architecture.

Add tests verifying:

### Isolation

A concept from Study Space A must never appear in Study Space B.

### Learning path isolation

The learning engine for Study Space A must only consider Study Space A.

### Student model isolation

Progress in Study Space A must not modify mastery in Study Space B.

### Teacher context isolation

The Teacher Agent must not receive unrelated Study Space concepts by default.

### API isolation

Requests scoped to a Study Space must never return data from another Study Space.

### Deletion isolation

Deleting one Study Space must not delete or corrupt another Study Space.

### Opportunity isolation

Teaching opportunities must belong to the correct Study Space.

### Background jobs

Scheduled processing must remain Study-Space scoped.

### Regression

Run the complete backend test suite and fix all failures caused by the architectural change.

---

# 26. DO NOT OVERENGINEER THE REPLACEMENT

Do not replace the global graph with another unnecessarily complicated abstraction.

The new system should be simpler.

Prefer:

```text
Study Space
    ↓
Concept structure
    ↓
Learning path
    ↓
Student state
    ↓
Teaching opportunities
```

over introducing another complex graph/network layer.

The architecture should be easy to reason about.

---

# 27. PRODUCT PHILOSOPHY

The app should feel less like:

> "An AI that knows everything you uploaded."

and more like:

> **"An intelligent tutor for each subject I choose to study."**

Each Study Space should feel like a dedicated tutor/course that understands:

* what the subject contains
* what the user has learned
* what the user has not learned
* what they are struggling with
* what should come next
* how to explain the material differently

The user should never feel that unrelated subjects are being mixed together.

---

# 28. IMPLEMENTATION PROCESS

Before changing code:

1. Inspect the current architecture.
2. Identify every component involved in the global/cross-document knowledge graph.
3. Identify which parts are still useful within a Study Space.
4. Produce a concise migration plan.
5. Implement the architectural change.
6. Update database migrations.
7. Update APIs.
8. Update learning orchestration.
9. Update Teacher Agent context.
10. Remove obsolete background jobs.
11. Update tests.
12. Update Wear OS UI/state/navigation.
13. Run the complete test suite.
14. Fix regressions.
15. Verify that multiple Study Spaces can be used independently.

Do not stop after identifying the required changes. Implement them.

---

# 29. FINAL ACCEPTANCE CRITERIA

The task is complete only when all of the following are true:

* There is no automatic cross-Study-Space connection discovery.
* There is no global knowledge graph required for learning.
* Each Study Space has its own concepts and learning structure.
* Each Study Space has its own learning path.
* Student progress is isolated by Study Space.
* Teaching opportunities are isolated by Study Space.
* Teacher Agent context is isolated by Study Space.
* External knowledge can still deepen the current subject.
* Skip generates another teaching strategy for the current subject.
* APIs are Study-Space scoped.
* Background jobs are Study-Space scoped.
* Obsolete connection infrastructure has been removed rather than merely hidden.
* Database migrations are clean.
* Existing valid data is preserved where appropriate.
* The Wear OS UI no longer mixes unrelated subjects.
* The complete test suite passes.
* Multiple Study Spaces can be opened and studied independently without restarting the app.
* The architecture is simpler than the previous global-graph approach.

## FINAL PRINCIPLE

**One Study Space = one coherent learning world.**

The system should go deep within that world.

It should understand the subject, build a useful progression, adapt to the student, and teach creatively.

It should not try to make every subject connected to every other subject.

**Depth and coherence within a subject are more valuable than forced breadth across subjects.**
