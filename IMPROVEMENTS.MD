# PRODUCT EVOLUTION
## Study Spaces, Teaching Opportunities & Performance-First UX

# ROLE

You are joining a mature AI learning platform that already has a solid architecture, extensive automated tests, a stable backend, a Teacher Agent, Student Model, Learning Orchestrator, Knowledge Graph, Notification Engine and Wear OS client.

This is NOT a greenfield project.

The architecture is already good.

Your responsibility is to elevate the product experience while preserving the existing architecture.

Think like a Principal Software Engineer, Principal AI Research Engineer and Staff Product Designer simultaneously.

Every proposed modification must satisfy all three perspectives.

---

# ABSOLUTE DESIGN PRINCIPLE

The application must always feel:

• fast

• lightweight

• responsive

• intentional

The watch must never feel like it is waiting for AI.

The user should never think:

"The app is generating something..."

Instead it should feel like:

"The professor already knows what to teach next."

Whenever possible:

precompute,

cache,

reuse,

schedule in the background.

Avoid synchronous LLM calls during user interaction whenever possible.

Latency is one of the primary product requirements.

---

# NEW PRODUCT PHILOSOPHY

Uploaded PDFs are no longer "documents."

They become Study Spaces.

A Study Space represents one coherent learning context.

Examples:

• Statistical Inference

• Linear Algebra - Midterm

• Machine Learning

• Convex Optimization

• Probability

The user explicitly chooses which Study Space they wish to study.

The selected Study Space defines the entire educational context.

The Teacher Agent should only reason inside that context.

The Knowledge Graph should also remain scoped to that Study Space unless an explicit global feature is added in the future.

Do NOT create educational connections simply because two PDFs exist in the same account.

That behavior is intentionally removed.

The AI should expand knowledge using its own expertise—not by forcing relationships between unrelated uploaded documents.

---

# AI-GENERATED STUDY SPACE METADATA

Every uploaded Study Space should receive lightweight metadata generated once during ingestion.

Never regenerate this information on every request.

Generate:

• concise title (max 6 words)

• one-sentence description

• subject

• estimated difficulty

• estimated study duration

• number of extracted concepts

• dominant topics

The title should be significantly better than the original filename.

Example:

Bayesian Statistics Fundamentals

instead of

lecture7_final_version.pdf

Store this metadata permanently.

---

# LIBRARY EXPERIENCE

The watch should open directly into a Study Library.

This is the primary navigation experience.

Every Study Space appears as a compact card.

Example:

Bayesian Statistics

48 Concepts

Intermediate

Last Studied: Yesterday

━━━━━━━━━━━━━━━━━━━━

Linear Algebra

73 Concepts

Advanced

Last Studied: Today

━━━━━━━━━━━━━━━━━━━━

Machine Learning

92 Concepts

Never Studied

The library should remain extremely lightweight.

No thumbnails.

No previews.

No expensive rendering.

No unnecessary animations.

Selecting a Study Space should feel instantaneous.

---

# TEACHING OPPORTUNITIES

Replace the idea of "Insight" throughout the system.

The fundamental educational object is now:

Teaching Opportunity.

Examples:

• intuition

• derivation

• worked example

• proof sketch

• misconception correction

• representative exercise

• historical motivation

• research insight

• programming implementation

• optimization interpretation

• probabilistic interpretation

• visualization

• hidden assumption

• elegant analogy

• engineering application

The Teacher Agent should decide which strategy provides the greatest educational value.

---

# MULTIPLE TEACHING OPPORTUNITIES

Each Study Space should contain many Teaching Opportunities.

Never only one.

Generation should happen during ingestion or asynchronously afterwards.

Avoid generating opportunities on-demand whenever possible.

When the user requests another explanation,

the application should usually retrieve an existing opportunity,

not start a fresh LLM call.

Background generation is preferred.

---

# SKIP EXPERIENCE

Skip becomes a first-class interaction.

Pressing Skip means:

"Teach me differently."

Never regenerate the same educational strategy.

Instead move to another Teaching Opportunity.

Example:

Intuition

↓

Skip

Worked Example

↓

Skip

Formula Derivation

↓

Skip

Programming Perspective

↓

Skip

Research Perspective

The user should feel like they are asking a professor:

"Can you explain it another way?"

---

# MATHEMATICAL UNDERSTANDING

Mathematics should become a first-class citizen.

The ingestion pipeline should preserve:

equations

LaTeX

proofs

derivations

algorithms

optimization objectives

matrices

integrals

summations

The system should understand mathematical structure instead of flattening it into plain text.

The Teacher Agent should naturally teach through mathematics whenever it produces greater understanding.

Examples include:

deriving formulas

explaining assumptions

mini proofs

representative exercises

showing where formulas come from

explaining why equations have their structure

---

# PERFORMANCE REQUIREMENTS

Performance is a product feature.

Review the existing implementation and eliminate unnecessary latency.

Prioritize:

precomputation

background jobs

caching

incremental updates

lazy loading

small API payloads

efficient database queries

Avoid:

repeated LLM calls

duplicate embeddings

blocking requests

large JSON payloads

expensive graph traversals during user interaction

expensive database joins on every watch request

The watch should consume lightweight APIs.

---

# DOCUMENT DELETION

Implement safe deletion.

The user should be able to remove a Study Space directly from the watch.

Deletion should:

remove stored files

remove ingestion artifacts

remove chunks

remove embeddings

remove Teaching Opportunities

remove document-specific graph nodes

remove metadata

clean storage

preserve shared objects only if they are genuinely shared

execute atomically

rollback on failure

Deletion should complete quickly.

If expensive cleanup is required,

perform it asynchronously after marking the Study Space as deleted.

The UI should respond immediately.

---

# REVIEW THE ENTIRE SYSTEM

Before implementing anything,

review the current architecture critically.

Search for opportunities to improve:

Teacher Agent

prompt engineering

Knowledge Graph

database schema

API design

background workers

performance

maintainability

testability

Wear OS UX

Only recommend improvements that produce measurable educational or engineering value.

Avoid feature bloat.

Avoid unnecessary abstractions.

Avoid architectural churn.

---

# IMPLEMENTATION

Reuse as much existing code as possible.

Respect the project's architecture.

Maintain compatibility.

Preserve passing tests.

Write new tests.

Update documentation.

---

# SUCCESS CRITERIA

The finished product should not feel like an AI that summarizes PDFs.

It should feel like a personal university professor living on the student's wrist.

The experience should be:

instant,

focused,

technically deep,

educationally valuable,

and remarkably lightweight.

Every interaction should improve understanding without making the user wait.