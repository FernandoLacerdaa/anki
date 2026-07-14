# Knowledge Engine & AI Pipeline — Canonical Specification

Design-only phase (per `STEP2_KNOWLEDGE_ENGINE_AND_AI_PIPELINE.md`). No production code in this document — implementation begins at Step 3, Milestone 1 only (§10). Builds on the approved Step 1 architecture (`docs/design-doc.md`): FastAPI, provider-agnostic `LLMClient`, SQLite→Postgres, MinIO→S3, JIT content generation, FSRS-per-concept. This doc does not redesign any of that.

Every phase below states where it **extends** vs. **revises** a Step 1 decision, since the instruction is to critique rather than assume.

---

## Phase 1 — Knowledge Ontology

**First-principles question:** what exists inside this system? Two different kinds of things are being conflated in the source doc's flat 25-item list, and separating them is the single most important design decision in this phase:

1. **Narrative dimensions** of a concept — prose that describes *this concept's* intuition, definition, why-it-matters, historical motivation. These never have their own identity or relationships to *other* concepts; they're properties of exactly one concept. Step 1 already modeled these correctly as `concept_dimensions` (sparse, JIT-populated, grounding-tagged). **Unchanged.**
2. **First-class knowledge nodes** — Theorem, Proof, Formula, Algorithm, Example, Counterexample, Application, Misconception, Historical Fact, Mental Model, Analogy, Visualization, Question, Challenge, Exercise, Research Topic, Programming Implementation, Industry Application, Dataset. Each of these can relate to *multiple* concepts, to each other, and needs independent lifecycle/verification. These need to be real graph nodes, not text fields.

Trying to model both as one flat 25-table (or 25-dimension) scheme is the "combinatorial explosion" mistake Step 1 already flagged for content generation — the same mistake recurring one layer down. The fix: **generalize `concepts` into a single polymorphic `knowledge_nodes` table** with a `node_type` discriminator, shared fields, and a `type_fields` JSON payload for type-specific structure. One table, one migration, one CRUD path, twenty node types — not twenty tables.

Source/provenance entities (**Document, Course, Book, Paper**) are not knowledge nodes — they're provenance containers. `Document` already exists (Step 1). `Course`/`Book`/`Paper` become a lightweight `sources` table (`source_type` discriminator), referenced by `knowledge_nodes.source_id` for citation. **Professor Note** is a distinct thing again: a human-authored annotation attached to any node, and it matters because it introduces a grounding tier *above* "grounded" — `human_verified` — which the scoring/trust system (§9) treats as strictly more trustworthy than anything the LLM produced alone.

### Shared fields (every `knowledge_nodes` row)

| Field | Notes |
|---|---|
| `id` | uuid |
| `node_type` | discriminator, enum below |
| `title` | short label |
| `body` | markdown, may embed LaTeX |
| `type_fields` | JSON, schema keyed by `node_type` (§5) |
| `grounding` | `grounded` \| `inferred` \| `general_knowledge` \| `human_verified` (extends Step 1 §3.3) |
| `source_id` / `source_span` | which Document/chunk this traces to, nullable for `general_knowledge` |
| `confidence` | 0–1, extraction confidence |
| `status` | `draft` → `active` → `merged` → `archived` (Step 1's existing lifecycle, now generic) |
| `merged_into_node_id` | dedup pointer |
| `created_at` | |

### Node type catalog

| Node type | Purpose | Required type_fields | Relationships it typically has | Lifecycle notes |
|---|---|---|---|---|
| `concept` | Anchor of the graph; everything else attaches to ≥1 concept | — | `requires`, `generalizes`, `sibling`, `application_of` (from others) | Gets FSRS `review_state` (only type that does — see below) |
| `definition` | Precise statement of what a term means | `defines_node_id` | `explains` → concept | Rarely revised once grounded |
| `theorem` | Formal claim | `statement` | `proves` ← proof, `requires` → prerequisite concepts | Immutable once verified |
| `formula` | Symbolic expression | `latex`, `variables[]` | `derived_from`, `used_in` | Validated: LaTeX must parse (§3 quality check) |
| `proof` | Justification of a theorem | `proves_node_id`, `steps[]` | `proves` → theorem, `depends_on` → lemmas | Verification is expensive — flagged `draft` until a stronger-model pass confirms step validity |
| `algorithm` | Procedure | `steps[]`, `complexity` | `implements` ← programming_implementation | |
| `example` | Illustrative instance | `illustrates_node_id` | `supports` → concept/theorem | |
| `counterexample` | Instance that breaks a naive generalization | `refutes_node_id` | `contradicts` → the naive claim | High pedagogical value — feeds Misconception Detector |
| `application` | Real-world use | `domain` | `application_of` → concept | |
| `misconception` | Named, recurring wrong belief | `description`, `corrects_node_id` | `often_confused_with`, `contradicts` | Created by Misconception Detector (§4), not ingestion |
| `historical_fact` | Dated event/motivation | `date_or_era` | `historically_precedes`, `motivated_by` | Highest hallucination risk — never `grounded` unless traced to source text; else `general_knowledge` and visibly flagged |
| `mental_model` | Reusable reasoning frame | — | `explains` → multiple concepts | |
| `analogy` | Structure-preserving mapping | `source_domain`, `target_domain`, `mapping[]` | `visualized_by`, `explains` | |
| `visualization` | Diagram/plot spec | `viz_type` | `visualized_by` ← concept/formula | V2: auto-rendered via code-execution tool |
| `question` | Assessment prompt | `question_type`, `answer` | `challenges` → concept, `often_confused_with` (if targets a misconception) | Generated JIT (Step 1), cached in `content_items` — a `question` node is the *template*, `content_items` rows are its rendered instances |
| `challenge` | Harder/open-ended question | same as question + `difficulty_tier` | same | |
| `exercise` | Practice problem set item | `solution_ref` | `application_of` | |
| `research_topic` | Open problem / frontier area | — | `generalizes` from concept | V2 scope (Research Agent) |
| `programming_implementation` | Code reference | `language`, `repo_or_snippet` | `implements` → algorithm | V2 scope |
| `industry_application` | Company/product usage | `company` | `application_of` | V2 scope |
| `dataset` | Named dataset | `source_url` | `used_in` | V2 scope |

**Validation rules (deterministic, enforced at graph-insertion, §3):** every node except `concept`, `mental_model`, and `historical_fact` (which may stand with only an `explains`/`motivated_by` edge) must have ≥1 edge to a `concept` at insertion time — an unconnected node is a quality-verification failure, not a valid graph member. `formula.type_fields.latex` must parse. `misconception` nodes may only be created by the Misconception Detector agent, never by the ingestion Extraction Agent (a misconception isn't "in" a textbook — it's inferred from a *learner's* behavior).

**FSRS scoping decision (explicit, extends Step 1 §5/§9):** only `concept` nodes get a `review_state` row. A `theorem` or `formula` is *taught through* its owning concept's content items, not independently scheduled — this is what prevents FSRS-state explosion across 20 node types, and it's why `misconceptions` as a dedicated table (Step 1) is now folded into `knowledge_nodes` with `node_type=misconception` (its `resolved_at` semantics move into `status=archived`).

---

## Phase 2 — Relationships

The source doc lists 19 edge examples with real overlap (`requires`/`depends_on`, `compares`/`contradicts`/`often_confused_with`). Consolidated to **14 edge types** in five families, each with a fixed direction (no bidirectional storage — inverses are *derived*, never separately persisted, to avoid the two rows going out of sync):

| Family | Edge | Direction | Meaning | Constraints |
|---|---|---|---|---|
| Structural | `requires` | A→B | Must understand A before B (prerequisite) | Concept→Concept only; must be acyclic (checked at insertion) |
| Structural | `generalizes` | A→B | A is the general case of B | inverse `specializes` is derived, not stored |
| Structural | `sibling` | A↔B | Same level, no hierarchy, commonly co-taught | symmetric; store once, from lower id → higher id |
| Justificatory | `derived_from` | A→B | A's formula/result follows from B | Formula/Theorem → Formula/Theorem/Concept |
| Justificatory | `proves` | A→B | A (a proof) establishes B (a theorem) | Proof→Theorem only |
| Justificatory | `motivated_by` | A→B | A exists because of historical/practical need B | any→HistoricalFact or Application |
| Justificatory | `supports` | A→B | A (example/data) is evidence for B | Example/Dataset→Concept/Theorem |
| Explanatory | `explains` | A→B | A (definition/mental_model/analogy) clarifies B | →Concept/Theorem/Formula |
| Explanatory | `visualized_by` | A→B | A is depicted by visualization B | Concept/Formula→Visualization |
| Applied | `implements` | A→B | A (code) realizes algorithm/theorem B | ProgrammingImplementation→Algorithm/Theorem |
| Applied | `used_in` | A→B | A (formula/algorithm/dataset) is used inside B | →Application/IndustryApplication |
| Applied | `application_of` | A→B | A is a concrete application of concept B | Application/Example/Exercise→Concept |
| Contrastive | `contradicts` | A↔B | Logically incompatible claims | symmetric; Theorem/Counterexample↔Concept/Misconception |
| Contrastive | `often_confused_with` | A↔B | Pedagogically confused pair (drives Misconception content) | symmetric, Concept↔Concept or Concept↔Misconception |
| Temporal | `historically_precedes` | A→B | A chronologically/conceptually predates B | HistoricalFact→HistoricalFact/Concept; may carry a `superseded: bool` flag rather than a separate "replaces" edge type (avoids adding a 15th type for one narrow case) |

Dropped from the source list as redundant, with reasoning: `depends_on` (subsumed by `requires` for concepts, `derived_from`/`implements` for artifacts — a generic catch-all edge type is exactly the kind of un-scored-able vagueness the scoring function in §9 can't use); `specializes`, `compares`, `challenges`, `replaces` (each is either an inverse of a stored edge, a synonym, or better expressed as a flag on an existing edge — see `historically_precedes.superseded`). `Question`/`Challenge` nodes reach their target via `application_of`/`explains` rather than a bespoke `challenges` edge — one fewer type, no loss of expressiveness.

`concept_edges` (Step 1) generalizes to `knowledge_edges` with this 14-value `relation_type` enum, up from Step 1's MVP subset of 5 — the extra 9 activate as Phase 1's new node types come online (Milestone 5, §10), not all at once.

---

## Phase 3 — Knowledge Extraction Pipeline

Ten stages, each with a hard input/output contract. Deterministic stages do not call an LLM at all — matches the source doc's explicit instruction not to reach for AI where an algorithm suffices.

| # | Stage | Input | Output | LLM? |
|---|---|---|---|---|
| 1 | **Document ingestion** | raw file + user_id | `Document` row (`status=uploaded`) + bytes in storage | No |
| 2 | **OCR** | Document | raw text per page + confidence | Only if `OCR_BACKEND=llm_vision` (Step 1 adapter); default Tesseract path is No |
| 3 | **Cleaning** | raw OCR text | normalized text: headers/footers/page-numbers stripped, hyphenation fixed, LaTeX/math spans preserved | No — regex/heuristic |
| 4 | **Chunking** | cleaned text | page-anchored `DocumentChunk` rows, ~500–1000 tokens, heading-aware splits | No — deterministic |
| 5 | **Concept + node extraction** | chunk batch + neighboring chunks for context | candidate `knowledge_nodes` (any type), `status=draft`, `grounding=grounded`, tagged to source chunk | **Yes** — Extraction Agent, structured output (§5) |
| 6 | **Relationship extraction** | candidate nodes + top-K similar *existing* nodes (embedding search) | candidate `knowledge_edges` with `relation_type` + confidence | **Yes** — same Extraction Agent, second structured call |
| 7 | **Entity resolution** | candidate nodes vs. existing graph | each candidate marked `new` / `merge_into:<id>` | Embedding similarity first; **LLM adjudication only above the ambiguity threshold** (Step 1's existing pattern, generalized past Concept-only) |
| 8 | **Duplicate detection** | candidates *within this ingestion run* | collapse near-identical extractions from overlapping chunk windows | No — pure embedding similarity, no adjudication needed (this is extraction noise, not real-world coreference — that distinction is why it's a separate stage from #7) |
| 9 | **Graph insertion** | resolved nodes/edges | persisted rows; `status=active` if high-confidence, else `status=draft` pending review; `review_state` initialized **only** for new `concept` nodes | No |
| 10 | **Quality verification** | newly inserted subgraph | pass / flagged-for-review | Deterministic checks (orphan nodes, malformed `type_fields`, unparseable LaTeX) run first; a cheap-tier LLM "sanity pass" flags likely-fabricated `historical_fact`/`general_knowledge` content for human review — it never auto-deletes, only flags (grounding tag already makes this auditable per Step 1) |

**Deliberate deviation from the source doc's diagram:** it places "Teacher content generation" and "Persistence" as pipeline stages 9–10, after quality verification. Step 1 already decided (and the user approved) that content generation is **JIT, not part of ingestion** — generating all content up front for every node reintroduces the exact combinatorial-explosion problem Step 1 was designed to avoid, and defeats personalization (content generated before any student model exists can't be targeted). This spec keeps ingestion ending at **quality verification → persistence**; "Teacher content generation" is a downstream, on-demand consumer of the persisted graph, detailed in §4/§6. Flagging this explicitly per the instruction to redesign rather than silently assume.

---

## Phase 4 — LLM Agents

The source doc proposes 11 agents. Critiqued and consolidated to **5 LLM agents + 1 deterministic service** — merging where inputs/outputs overlap, cutting where no real reasoning is needed:

| Kept as | Absorbs | Why |
|---|---|---|
| **Extraction Agent** | Document Agent, Concept Extraction Agent, Knowledge Graph Agent | All three operate on the same chunk-batch input; splitting them into separate agent classes adds orchestration cost with no independent value. "Document Agent" in particular is mostly deterministic (stages 1–4) — the only LLM call it might need is OCR fallback, already owned by the `DocumentParserClient` adapter (Step 1), not a new agent. |
| **Entity Resolution Agent** | (dedup portion of Knowledge Graph Agent) | Distinct trigger (similarity-threshold breach) and distinct failure mode (false-merge) from extraction — worth its own prompt/eval, but it's one focused adjudication call, not a general "graph agent." |
| **Content Generation Agent** | Question Generator, Insight Generator, Connection Discovery Agent, Analogy Generator | All four share the identical input contract (concept + graph neighborhood + student model state) and differ *only* in prompt template + output schema, keyed by `content_type` — exactly Step 1's existing JIT `content_items` design. Four agent classes would be four copies of the same orchestration code; one parameterized agent is what Step 1 already built the schema for. |
| **Misconception Detector Agent** | — | Kept standalone: unique trigger (a student's *response pattern*, not a concept in isolation) and unique output (`misconception` node + `often_confused_with` edge) that no other agent produces. |
| **Research Agent** | — | Kept, but **scoped to V2** (matches Step 1's roadmap) — specified here so its interface is stable when V2 arrives, not implemented now. |
| *(cut as an LLM agent)* **Memory Manager** → **Student Model Service** | — | FSRS updates and the derived composites in §7 are arithmetic on stored state, not a reasoning task. Renamed and moved to a deterministic service — this is the doc's own "don't add AI where an algorithm is better" instruction applied to itself. |

**"Teacher Agent" is not a 6th agent.** Per the source doc, it's "the soul of the project" — but structurally it is the *persona/prompt-strategy layer* (§6) that the Content Generation Agent's system prompts implement, not a separate model call. Treating it as an architectural layer rather than an agent avoids agent-count sprawl while still giving it the dedicated design attention §6 asks for.

### Agent specs

**Extraction Agent**
- *Mission:* turn a chunk batch into candidate knowledge nodes + edges to the existing graph.
- *Inputs:* chunk text + document metadata + top-K embedding-similar existing nodes (context for edge extraction).
- *Outputs:* `ExtractedNodeBatch`, `ExtractedEdgeBatch` (schemas, §5).
- *Prompt strategy:* two sequential structured calls per chunk batch — node extraction first (asks "what named concepts/theorems/formulas/examples/etc. appear here"), then edge extraction with the node list *plus* nearby existing-graph nodes as context (asks "how does each new node relate to the others and to what's already known").
- *Failure modes:* over-extraction (turning every sentence into a node — mitigated by a minimum-salience instruction + confidence threshold below which nodes are discarded, not persisted as low-quality drafts); hallucinated edges to unrelated existing nodes (mitigated by only offering top-K *embedding-similar* candidates as edge targets, never the whole graph).
- *Model tier:* strong (concept/theorem correctness matters; errors propagate through the whole graph).

**Entity Resolution Agent**
- *Mission:* adjudicate ambiguous merges the embedding step alone can't resolve.
- *Inputs:* candidate node + its nearest existing-node neighbor(s) above the similarity threshold, both full text.
- *Outputs:* `merge` | `distinct`, with a one-line justification (kept for the audit trail, not shown to the learner).
- *Failure modes:* false merge (two genuinely distinct concepts collapsed) is worse than a false split (duplicate concepts, cheap to later re-merge) — prompt and threshold both tuned conservatively toward *not* merging.
- *Model tier:* medium — this is a bounded comparison task, not open generation.

**Content Generation Agent**
- *Mission:* produce one grounded, cached `content_item` for a given (concept, content_type, student_model_snapshot).
- *Inputs:* concept + its dimensions + its graph neighborhood (for Connection/Analogy types) + relevant `misconception` nodes (for Common Mistake type) + student model summary (mastery, recent misses) for calibration.
- *Outputs:* schema keyed by `content_type` (§5).
- *Prompt strategy:* one shared system prompt encoding the Teacher philosophy (§6) + a per-content-type template supplying the specific instruction and output schema.
- *Failure modes:* generic/textbook-flavored output (the doc's #1 complaint about naive AI tutors) — mitigated by requiring the prompt to cite the *specific* graph neighborhood (named related concepts, named misconceptions) rather than generating in a vacuum.
- *Model tier:* cheap/fast default for Recall/Connection; strong tier reserved for Deep Question/Challenge/Analogy where quality is more visible to the learner.

**Misconception Detector Agent**
- *Mission:* given a wrong or confused response, decide whether it reflects a *named, recurring* misconception (vs. a one-off slip) and if so, materialize/update a `misconception` node.
- *Inputs:* the response, the content_item it answered, the concept's existing `misconception` nodes (avoid duplicating), recent response history for this concept.
- *Outputs:* `NoMisconception` | `ExistingMisconception(id)` | `NewMisconception(description, corrects_node_id)`.
- *Failure modes:* over-labeling single mistakes as durable misconceptions — mitigated by requiring ≥2 occurrences (deterministic gate) before the agent is even invoked; the agent only runs to *characterize*, not to decide *whether* a pattern exists.
- *Model tier:* strong (mischaracterizing a misconception actively misleads future teaching).

**Research Agent** *(V2, spec only)*
- *Mission:* given a `research_topic` node, surface and ingest relevant papers.
- *Inputs/outputs/tools:* deferred — will need a literature-search tool, not just the `LLMClient`. Not designed further here; revisit when V2 scope opens.

**Student Model Service** *(deterministic, no LLM)*
- FSRS stability/difficulty/retrievability updates on every `review_log` write; derived composites (mastery, mental_model_maturity, knowledge_gaps) recomputed on a nightly batch, not per-event (knowledge_gaps requires a graph traversal, wasteful at per-response frequency). Full spec in §7.

---

## Phase 5 — Structured Outputs

No free text crosses an agent boundary. Every LLM call target's a JSON Schema, enforced the same way Step 1's `LLMClient.generate_structured` already does it (Anthropic: forced tool-use; OpenAI: `json_schema` response format — no code changes needed here, this is exactly what that method was built for).

**Generic node envelope** (Extraction Agent output, one per candidate):
```json
{
  "node_type": "concept | definition | theorem | formula | proof | algorithm | example |
                counterexample | application | historical_fact | mental_model | analogy |
                visualization | question | challenge | exercise",
  "title": "string",
  "body": "string, markdown, may include $$LaTeX$$",
  "confidence": "number 0-1",
  "type_fields": "object, discriminated by node_type — see below"
}
```

`type_fields` per node_type (only the structurally load-bearing ones spelled out; the remainder follow the same shallow-object pattern):

```json
// formula
{ "latex": "string", "variables": [{"symbol": "string", "meaning": "string"}] }

// theorem
{ "statement": "string", "assumptions": ["string"] }

// proof
{ "proves_node_ref": "string (title or temp id of the theorem in this batch)", "steps": ["string"] }

// misconception  (never produced by Extraction Agent — Misconception Detector only)
{ "description": "string", "corrects_node_ref": "string", "trigger_pattern": "string" }

// question / challenge
{ "question_type": "recall | why | application | socratic",
  "prompt": "string", "answer": "string",
  "distractors": ["string"]  // only for MCQ-style
}

// analogy
{ "source_domain": "string", "target_domain": "string",
  "mapping": [{"source_element": "string", "target_element": "string"}] }
```

**Edge extraction output:**
```json
{
  "from_node_ref": "string",
  "to_node_ref": "string",
  "relation_type": "requires | generalizes | sibling | derived_from | proves | motivated_by |
                    supports | explains | visualized_by | implements | used_in |
                    application_of | contradicts | often_confused_with | historically_precedes",
  "confidence": "number 0-1"
}
```
(`*_node_ref` resolves to a real `id` at graph-insertion time, once entity resolution has run — the Extraction Agent never sees real ids, only within-batch references, which keeps it from hallucinating existing-graph ids.)

**Content Generation Agent output** — envelope shared across all content_types, `payload` shaped per type:
```json
{
  "content_type": "recall | deep_question | why_question | connection | analogy | common_mistake",
  "payload": { "hook": "string, <=20 words, watch card", "body": "string, <=90 words, L1 depth (see §6)" },
  "grounding": "grounded | inferred | general_knowledge",
  "cites_node_ids": ["string"]
}
```

**Entity Resolution Agent output:**
```json
{ "decision": "merge | distinct", "target_node_id": "string, present only if merge", "reason": "string" }
```

**Misconception Detector output:**
```json
{
  "decision": "no_misconception | existing | new",
  "misconception_node_id": "string, present if existing",
  "new_misconception": { "description": "string", "corrects_node_id": "string", "trigger_pattern": "string" }
}
```

---

## Phase 6 — Teacher Agent

Not a separate model call (§4) — this is the persona and prompt-strategy specification every Content Generation Agent call must implement.

**Teaching philosophy:** minimum-sufficient explanation; analogy-before-formalism; every unit ends in either a question or an explicit hook to the next concept — never a flat stop; never explain what a well-chosen next question could instead elicit.

**Depth levels (progressive disclosure):**
| Level | Length | Where shown | Trigger |
|---|---|---|---|
| L0 | ≤20 words | Watch card headline | default |
| L1 | ≤90 words | Watch card body (fits the 30–60s budget, Step 1) | default |
| L2 | 200–400 words | Companion app / dashboard, not the watch | "Explain more" tap |
| L3 | Research-grade, links to `research_topic`/papers | Companion app | V2+ |

**Socratic questioning rule:** never pose a question the student model estimates <20% likelihood of answering (calibrated against current `retrievability`, §7) — a question that's almost certainly failed teaches nothing and erodes engagement; difficulty should track retrievability, trending harder as mastery rises.

**Analogy strategy:** always structure-preserving (the `mapping[]` field in §5 is mandatory, not decorative) — a mapping table between source and target domain elements, not a one-line comparison; this is what separates a real analogy from a throwaway simile.

**Misconception correction pattern:** retrieve the specific `misconception` node via its `often_confused_with`/`contradicts` edges, never generate a generic "common mistakes include..." — always name the specific wrong belief, explain concretely why it breaks, then restate the correct model. Non-condescending framing ("many learners initially think X" rather than "you got this wrong").

**Connection introduction pattern:** always name both concepts explicitly in the first sentence, state the shared structure before elaborating — never a vague "this relates to what you learned before."

**Curiosity generation:** at generation time, the Content Generation Agent estimates a `surprise_score` (does this fact violate a naive expectation?) as part of its structured output for `curiosity`/`historical_note` content_types; the notification scorer (§8) can then bias toward high-surprise content without a second LLM call.

---

## Phase 7 — Student Model

Per (user, concept) — the FSRS state from Step 1 §9, extended with derived composites. All computed by the **Student Model Service** (deterministic, §4), not an LLM.

| Field | Computation | Update cadence |
|---|---|---|
| `retrievability`, `stability`, `difficulty` | FSRS (unchanged from Step 1) | on every `review_log` |
| `mastery` | normalized blend of retrievability + `mental_model_maturity` (below) — not raw FSRS stability alone, so a student who only ever nails Recall doesn't read as "mastered" | nightly batch |
| `mental_model_maturity` | (# distinct content_types answered correctly for this concept) / (# content_types attempted) — directly operationalizes Step 1's "resist rote drift" signal | nightly batch |
| `confidence` | response-latency variance (fast+consistent = confident) + optional explicit self-report | per response, rolling window |
| `knowledge_gaps` | graph traversal: concepts with a `requires` edge into this one that have low mastery | nightly batch (traversal is too expensive per-response) |
| `learning_velocity` | Δstability / Δtime over a trailing window | nightly batch |
| `curiosity` | rolling rate of "interesting" reactions, per concept and per topic cluster | per response, rolling window |
| `concept_confusion` | co-occurrence of wrong answers across `often_confused_with`-linked concept pairs | nightly batch |
| `transfer_ability` | accuracy on Application/Challenge content_types *specifically*, tracked separately from Recall accuracy — the gap between them is the signal, not either number alone | nightly batch |

---

## Phase 8 — Notification Engine (Decision Function)

Extends Step 1 §8's scorer to the full node/content-type universe. Kept deterministic and tunable by design — this is exactly where the source doc's "don't add AI where an algorithm is better" applies most: *which* concept and content_type to serve is a scoring problem, not a reasoning problem (the reasoning already happened when the content was generated).

```
score(concept, content_type) =
    w1 · (1 − retrievability)                 // forgetting risk
  + w2 · graph_centrality(concept)             // foundational bias (in-degree of `requires`)
  + w3 · misconception_recency(concept)        // unresolved confusion urgency
  + w4 · novelty_budget_pressure                // guarantees ≥30% first-exposure content/day
  + w5 · knowledge_gap_pressure(concept)        // from student model §7
  + w6 · curiosity_affinity(concept, content_type)  // matches recent "interesting" taps + surprise_score
  + w7 · interleaving_bonus                     // penalizes repeating last-N topic/content_type
  − w8 · fatigue_penalty                        // rises as daily notification count → cap
```

Weights are config, not code — tunable per Step 1's twelve-factor principle, expected to need iteration (Step 1 risk #4).

**Content-type selection** (secondary step, after a concept wins): rotate against the last N served types; bias toward types not yet attempted for this concept (raises `mental_model_maturity`); time-of-day shaping (Reminder-style content early, Curiosity/Historical in idle/evening slots, Challenge only once mastery is already high).

**Timing/fatigue as explicit circuit breakers, not LLM judgment calls:** quiet hours + daily cap + minimum inter-notification spacing (config); a fatigue counter (consecutive ignored/"didn't know" responses) that, above threshold, temporarily forces easier/Recall-weighted content to rebuild confidence before resuming normal scoring.

---

## Phase 9 — Evaluation

| Metric | How measured | LLM involved? |
|---|---|---|
| Concept coverage | % ingested chunks with ≥1 extracted node | No |
| Novel insight rate | % served content_items that are first-exposure vs. review | No |
| Educational depth mix | distribution of content_type served (guards against Recall over-representation) | No |
| Hallucination rate | automated span-match for `grounded` content + periodic human spot-check sample | Partial |
| Duplicate rate | % candidates caught by entity resolution/dup detection ÷ total candidates | No |
| Connection quality | "interesting" reaction rate specifically on `connection` content_type | No |
| Misconception detection precision/recall | offline eval against a human-labeled validation set | Offline only |
| Learning effectiveness | pre/post Challenge-type accuracy for concepts studied N days prior — a genuine causal question (well-suited to a proper pre/post or interrupted-time-series design once there's enough data) | No |
| User engagement | daily active response rate, latency trend | No |
| Curiosity generation | "interesting" taps ÷ notifications served | No |
| Transfer learning improvement | accuracy gap between Recall and Application/Challenge for the same concept, trending toward parity = success | No |

All computed in the existing weekly-digest batch job (Step 1 §3.6) — no new infrastructure.

---

## Phase 10 — Implementation Roadmap

Each milestone ships working, independently-testable software; dependencies are explicit. **Milestone 1 is what Step 3 implements.**

| # | Milestone | Depends on | Testable as |
|---|---|---|---|
| M1 | Deterministic pipeline stages 1–4 (ingest→OCR→clean→chunk), persisting `DocumentChunk` rows | Step 1 scaffold | Upload a PDF, verify correctly page-anchored chunks |
| M2 | Extraction Agent v1 — **Concept nodes only**, reusing Step 1's existing `concepts` table (no `knowledge_nodes` generalization yet) | M1 | Chunks → concept rows with grounding tags |
| M3 | Entity resolution + duplicate detection for concepts | M2 | Re-upload an overlapping doc, verify merge not duplicate |
| M4 | Relationship extraction — Step 1's 5 MVP edge types among concepts only | M3 | Graph query returns a sane prerequisite chain for a sample doc |
| M5 | Schema generalization: `concepts`→`knowledge_nodes`, `concept_edges`→`knowledge_edges`; add Definition/Example/Misconception(-detector-only)/Formula node types + their edges | M4 | A math-heavy sample doc produces correctly-linked Formula/Theorem/Proof nodes |
| M6 | Content Generation Agent (JIT), 6 MVP content_types, wired to Step 1's scorer stub | M2 (needs concepts; not blocked on M4/M5) | "Next content for user X" returns a real, grounded `content_item` |
| M7 | Student Model Service — full FSRS + derived composites (§7) + full scoring function (§8) | M6 | Simulated review sequence updates mastery/knowledge_gaps correctly |
| M8 | Misconception Detector Agent, wired into the response path | M5, M6 | A repeated wrong-answer pattern produces a `misconception` node + `often_confused_with` edge |
| M9 | Evaluation dashboard — §9 metrics computed nightly | M7, M8 | Metrics visible via API/simple page after a week of simulated use |
| M10 *(V2+)* | Research Agent + remaining deferred node types (ResearchTopic, ProgrammingImplementation, IndustryApplication, Dataset, full Paper/Course/Book source graph) | M9 | Deferred — spec stable, not built now |

---

## Relationship to Step 1's schema (summary)

- `concepts` → generalizes into `knowledge_nodes` at **M5**, not immediately — M2–M4 deliberately keep using Step 1's existing table so early milestones don't pay for the generalization before it's needed.
- `concept_edges` → generalizes into `knowledge_edges` at **M5**, enum expands from 5 to 14 relation types.
- `concept_dimensions` — **unchanged**, stays scoped to narrative per-concept text (§1).
- `misconceptions` (Step 1's dedicated table) — **folded into `knowledge_nodes`** with `node_type=misconception` at M5; the standalone table is deprecated at that point, not before.
- `content_items`, `review_state`, `review_logs`, `notifications_queue` — **unchanged**; §6–8 extend their usage (richer `payload` shape, fuller scoring function) without schema changes.

No code changes happen from this document. M1 implementation (Step 3) is the next actionable unit.
