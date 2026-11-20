# Anki — AI Learning Companion

An AI learning companion that turns uploaded documents into a knowledge graph and teaches through short, high-density interactions on a Samsung Galaxy Watch (Wear OS). Optimizes for mental-model construction, not flashcard recall.

See [`Claude_Master_Prompt_AI_Learning_Companion.md`](./Claude_Master_Prompt_AI_Learning_Companion.md) for the original product vision, [`docs/design-doc.md`](./docs/design-doc.md) for the architecture/MVP scope/roadmap, [`docs/knowledge-engine-design.md`](./docs/knowledge-engine-design.md) for the knowledge ontology/extraction pipeline/agent design, and [`docs/intelligence-layer-design.md`](./docs/intelligence-layer-design.md) for the student model, knowledge-state machine, learning orchestrator, and scoring function design.

## Project layout

- `backend/` — FastAPI service: ingestion pipeline, knowledge graph, orchestrator, Teacher Agent, notification engine, connection discovery, dashboard, REST API. Owns all intelligence; the clients are thin.
- `wearos/` — Kotlin/Jetpack Compose for Wear OS app. Thin presentation layer over the backend REST API. **Scaffolded, not built/verified** — see `wearos/README.md`.
- `android/` — Kotlin/Jetpack Compose companion app (upload, document history, embedded dashboard). **Scaffolded, not built/verified** — see `android/README.md`.
- `docker-compose.yml` — local MVP stack (API, worker, MinIO).
- `DEPLOYMENT.md` — production deployment guidance and checklist.

## Quickstart (backend)

```bash
cp .env.example .env
docker compose up --build
curl http://localhost:8000/health   # liveness
curl http://localhost:8000/ready    # readiness (checks DB connectivity)
open http://localhost:8000/dashboard  # knowledge graph + mastery/progress dashboard
```

Upload a document — this kicks off the full pipeline (parse → clean → chunk → extract concepts → build graph → generate one Teacher insight) in the background:

```bash
curl -F "file=@/path/to/lecture.pdf" http://localhost:8000/api/v1/documents
# => {"id": "...", "filename": "lecture.pdf", "status": "uploaded", ...}

curl http://localhost:8000/api/v1/documents/<id>              # check status (uploaded -> processing -> processed | error)
curl http://localhost:8000/api/v1/documents/<id>/concepts     # extracted concepts + their graph edges
curl http://localhost:8000/api/v1/documents/<id>/insights     # the one generated Teacher insight
```

Record a review response and see the student model update (FSRS state + composites + `knowledge_state`):

```bash
curl -X POST http://localhost:8000/api/v1/reviews \
  -H "Content-Type: application/json" \
  -d '{"concept_id": "<concept-id>", "content_item_id": "<content-item-id>", "response_type": "knew_it", "response_time_ms": 1500}'
# response_type: knew_it | didnt_know | interesting | explain_more

curl http://localhost:8000/api/v1/reviews/state/<concept-id>  # current student-model state for a concept
```

Ask the Learning Orchestrator what to teach next (decides only — never generates; that's still the Teacher Agent's job):

```bash
curl http://localhost:8000/api/v1/learning/next          # the winning candidate + full score breakdown + explanation
curl http://localhost:8000/api/v1/learning/candidates     # every eligible candidate, ranked, with per-component scores
curl "http://localhost:8000/api/v1/learning/explanation?concept_id=<id>&content_type=recall"  # re-explain any specific eligible candidate
```

Browse the teaching opportunities a document produced, and skip between them:

```bash
curl http://localhost:8000/api/v1/documents/<id>/opportunities   # every angle this document yields, with the strategy behind each
curl -X POST http://localhost:8000/api/v1/notifications/<id>/skip # "not this — teach me the same material a different way"
```

Run the Connection Discovery Engine to find cross-document relationships the student hasn't noticed (discovers *opportunities*, never generates the lesson — that's still the Teacher Agent's job):

```bash
curl http://localhost:8000/api/v1/connections/discover     # runs the full pipeline, returns newly found opportunities + per-stage metrics
curl http://localhost:8000/api/v1/connections/pending       # opportunities awaiting a decision
curl http://localhost:8000/api/v1/connections/<id>          # a single opportunity, with its full score breakdown
curl -X POST http://localhost:8000/api/v1/connections/<id>/approve
curl -X POST http://localhost:8000/api/v1/connections/<id>/reject
```

## Configuring providers

Everything is an env var (see `.env.example`) — swapping providers never requires a code change.

- **`LLM_PROVIDER`**: `anthropic` (default, needs `ANTHROPIC_API_KEY`) | `openai` (needs `OPENAI_API_KEY`) | `local` (any OpenAI-compatible server, e.g. Ollama — set `LOCAL_LLM_BASE_URL`) | `mock` (deterministic, schema-filling, no API key or network needed — good for local dev/demos).
- **`OCR_BACKEND`**: `tesseract` (default; requires the system `tesseract` binary, not pip-installable) | `llm_vision` (routes scanned pages through the configured `LLM_PROVIDER`'s vision input instead — only meaningful with `anthropic`/`openai`).
- **`EMBEDDING_PROVIDER`**: `sentence_transformers` (default, local, no API key) — used for concept dedup/merge.
- **`STORAGE_BACKEND`** / **`QUEUE_BACKEND`** / **`CACHE_BACKEND`**: see `docs/design-doc.md` §4 — MinIO/inline-queue/in-memory locally, S3/Redis-RQ/Redis in the cloud, same code either way.

## Running tests

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Tests never call a real LLM or embedding model: the ingestion-pipeline tests substitute a schema-aware fake `LLMClient` and a deterministic fake embedding client (see `app/tests/conftest.py` and `app/tests/test_ingest_pipeline.py`), and run the background job synchronously on a real worker thread so assertions don't need to poll.

## Current limitations (Step 3 vertical slice)

This is deliberately the smallest end-to-end slice that proves the architecture, not the full system. Explicitly out of scope for now (see `STEP3_FIRST_VERTICAL_SLICE_IMPLEMENTATION.md`):

- No notifications, scheduling, Wear OS app, spaced repetition, or student modeling yet.
- Exactly **one** Teacher insight is generated per document, for the single highest-graph-degree concept — no personalization signal exists yet to pick differently.
- Entity resolution/merge is purely deterministic (embedding-similarity threshold) — no LLM adjudication for ambiguous cases yet (planned per `docs/knowledge-engine-design.md` Milestone 3).
- Relationship extraction only proposes edges between concepts that co-occur in the *same chunk* — cross-chunk and cross-document relationship inference isn't implemented yet.
- Only the `concept` node type is implemented (Step 2's `knowledge_nodes` generalization to Theorem/Formula/Proof/etc. is Milestone 5, not yet built).
- `OCR_BACKEND=tesseract` requires the system `tesseract` binary; it hasn't been exercised against a real scanned document in this environment (not installed here) — the text-layer PDF path and the OCR *code path* are both implemented and unit-tested, but the actual Tesseract binary output hasn't been manually verified end-to-end.
- `GET /documents/{id}/insights` and `/concepts` filter by the document that *originally created* each concept; a concept merged in from an earlier document's upload won't show up under a later document that merely re-mentioned it.

## Student model (Step 4 Milestone 1)

`POST /reviews` updates FSRS state (stability/difficulty/retrievability) plus the composite signals and discrete `knowledge_state` machine described in `docs/intelligence-layer-design.md` §1-2. Known gaps:

- `transfer_ability` is approximated via `deep_question`/`why_question` accuracy until dedicated Application/Challenge content types exist (Step1 roadmap V1).
- `mental_fatigue` and `preferred_learning_style` are per-user (not per-concept) fields designed in §1 but not yet implemented — they need a fuller session-tracking concept than Milestone 2's `cognitive_load` approximation covers.
- `mastery` is a simple recomputed-from-scratch weighted blend each time, not a temporally-smoothed estimate — it can look overconfident with very few data points.

## Learning Orchestrator & Scoring Engine (Step 4 Milestone 2)

`GET /learning/next` answers "what's the single most valuable thing to teach this student right now?" — entirely deterministically (`STEP4_MILESTONE2.MD`'s explicit constraint: no LLM decision-making). Candidate generation (`app/pipeline/orchestrator/candidates.py`) enumerates eligible (concept, content_type) pairs from the student model; scoring (`scoring.py`) combines 11 named, independently-testable, equally-weighted-by-default components (expected learning gain, novelty, retention benefit, transfer potential, connection potential, curiosity, cognitive load, current mastery, time since last interaction, knowledge-state priority, concept maturity) into one score with zero hidden weights; every decision carries a structured, machine-readable explanation (`explanation.py`) that's pure serialization of the score breakdown, not a new inference.

Curiosity engine and long-term memory persistence (§6, §8) remain designed-but-not-built; personal curriculum (§9) too. Notification wiring and explainability, originally slotted for later milestones in this table, shipped under FINAL_STEP instead (see below) once a real Teacher Agent existed to generate what the orchestrator decides. Known gaps in what *is* implemented:

- `cognitive_load` is a lightweight recent-error-rate proxy (last 10 graded responses, any concept) — not the fuller session-aware model §1 designs; a real session concept doesn't exist yet.
- Candidate generation draws on Milestone 1's data; Milestone 3's discovered connections are *not yet* wired back in as a candidate source (they're exposed via their own `/connections` API instead — see below) — Curiosity Engine output (Milestone 6) also isn't wired in yet.
- "Challenge" is a valid candidate type with no content generator behind it yet (no dedicated Application/Challenge content_type exists — Step1 roadmap V1); the orchestrator can select it, but nothing renders it until the Teacher Agent gains that capability.
- Only a lightweight queue-size guard exists against unbounded notification growth (see the FINAL_STEP section below) — full quiet-hours/daily-cap logic (§7) isn't implemented.

## Connection Discovery Engine (Step 4 Milestone 3) — superseded by Knowledge Expansion

> **Retired from the active loop** by the Knowledge Expansion Engine (see "Knowledge Expansion" below). The `/connections/*` API and `app/pipeline/connection_discovery/` still work and are still tested, but the scheduler and Teacher Agent no longer use them: cross-document connections are now opt-in and rare, per FEATURES.md. The rest of this section describes the original design.

`GET /connections/discover` proactively finds educational relationships the student probably hasn't noticed — e.g. "PCA and least squares both rely on eigenvectors and projections" when those were uploaded in unrelated documents weeks apart. This is knowledge synthesis, not retrieval: it's a separate, self-contained pipeline (`app/pipeline/connection_discovery/`) that doesn't feed into the Milestone 2 orchestrator yet (deliberately out of scope — see below), and produces a queue of *opportunities* for a future Teacher Agent to eventually turn into lessons, not lessons themselves.

**Discovery pipeline** (`pipeline.py`), every stage logged with timing and counts:
1. **Candidate pair generation** (`candidate_pairs.py`) — cross-document concept pairs only; same-document pairs are already covered by Step3's extraction-time relationship extraction, and skipping them is most of what keeps this from being an O(N²) scan.
2. **Graph-based filtering** — drops pairs that already have a `ConceptEdge`, or a previously-discovered `ConnectionOpportunity` (in either order — dedup is order-agnostic).
3. **Similarity search** — cosine similarity over each concept's embedding, reused directly from `Concept.embedding` as already computed at ingestion time (Step3) — no new embedding-provider calls at all. Kept to a moderate band (0.55–0.85): below it, unrelated; above it, dedup territory, not discovery.
4. **Structural pattern detection** (`structural_patterns.py`) — shared prerequisites (via `prerequisite` edges) and BFS graph distance between the pair (`None` = no path at all, itself a signal).
5. **Ranking** (`scoring.py`) — 10 named, visible-weight components (educational value, novelty, transfer learning potential, surprise, conceptual distance, graph distance, student readiness, prerequisite completeness, current curiosity, future usefulness), each independently testable; every score ships with a structured, machine-readable explanation (`explanation.py`).
6. **LLM validation** (`llm_validation.py`) — runs *only* on the top-`k` deterministically-ranked candidates (default 5). The LLM never searches or ranks, only judges genuineness and enriches with a connection type (from an open, extensible vocabulary — see `types.py`), evidence, confidence, teaching angle, and difficulty.
7. **Teacher Queue** — persisted to `connection_opportunities` with status `pending` (genuine + confident enough) or `rejected`, exposed via the API. `approve`/`reject` only change status — no content is ever generated here.

**Algorithms used:** document-bucketed pair generation (not brute-force over the whole graph), cached cosine similarity (no recomputation), BFS shortest-path, set intersection for shared prerequisites — all deterministic, all unit-tested in isolation.

**Current limitations:**
- Candidate pair generation is O(N×M) over the pruned (cross-document, unconnected) subset, not a true vector index — fine at MVP scale; a real ANN index (e.g. FAISS/hnswlib) is the documented path once the graph gets large.
- Only `concept`-to-`concept` connections are possible in practice today (Formula/Algorithm/Course node types are Step2's Milestone 5, not yet built) — the connection-*type* vocabulary already spans the fuller taxonomy (formula_to_formula, historical_evolution, duality, etc.) so nothing here needs to change when those node types ship; the types just aren't produced yet since the underlying nodes don't exist.
- Discovered connections aren't wired into the Learning Orchestrator's candidate pool yet — they're a separate, independently-browsable queue via `/connections/*` for now, by design (this milestone's explicit scope boundary), not an oversight.
- `future_usefulness` and `transfer_learning_potential` are graph-centrality/transfer-ability proxies, not a real notion of "will matter in a future course" — there's no curriculum/future-topic data yet to ground that in.
- No caching layer beyond reusing stored embeddings — repeated discovery runs still redo the graph queries each time (acceptable at MVP scale, a documented tradeoff, not a bug).

## Product Experience (FINAL_STEP)

`FINAL_STEP_PRODUCT_EXPERIENCE.md` asked for a genuinely months-long scope — native Wear OS +
Android apps, production deployment, months of real usage validation. This sandbox has **no
Android SDK, gradle, JDK, Node, or Docker** (checked directly before starting) — the split below
reflects what could actually be built and verified here versus what's a best-effort scaffold.

**Built and verified (backend, same testing discipline as every step before):**
- **Teacher Agent** (`pipeline/generation/adaptive_teacher.py`) — generates 2-5 adaptively-chosen
  blocks per response (from a 16-block palette: definition, intuition, analogy, misconception,
  challenge question, etc.), never a fixed template, consuming the knowledge graph, student
  model, orchestrator decision, discovered connections, and review history. Additive to Step3's
  single-insight generator, which is untouched and still used at ingestion time.
- **Notification Engine** (`pipeline/notification/`) — turns an orchestrator decision + Teacher
  Agent generation into a queued notification with a structured, machine-readable "why now / why
  this / why for this student" (`GET/POST /notifications/*`). All 7 interaction types (dismiss,
  save for later, teach me more, show another analogy, too easy, too difficult, not relevant)
  feed back into the Student Model via the *existing* `record_review` contract — no student-model
  code was modified to support them.
- **Continuous learning loop, actually continuous** — `scheduling/scheduler_worker.py` (APScheduler)
  now periodically calls the notification engine and connection discovery, closing a real gap:
  Step 1's worker was a stub the whole project, and its own comment had gone stale once Steps 2-4
  built the pipelines it was waiting for.
- **Dashboard** (`GET /dashboard`) — a self-contained HTML/JS page (no build tooling available,
  so no framework) visualizing the knowledge graph (click a concept for detail), mastery/transfer/
  curiosity, misconceptions, discovered connections, and knowledge gaps — deliberately not
  streaks/points. Verified against a real running server with real seeded data; the client-side
  JS/SVG rendering itself couldn't be visually verified (no browser in this sandbox).

**Scaffolded, not built or verified** (`wearos/`, `android/`): real Kotlin/Compose source —
MVVM, Hilt DI, Retrofit, Repository pattern — for a tight vertical slice each (not all 9+ screens
requested), with READMEs stating exactly what's real versus stubbed. Zero business logic on
either client, matching every architectural decision from Steps 1-4.

## Mathematical understanding & teaching strategies (OPUS)

`OPUS.md` asked for one thing above all: make the system *mathematically aware*, and make it teach
the same idea from genuinely different perspectives. Everything below is additive — no existing
subsystem was redesigned, and the pre-OPUS schema, APIs and tests all still hold.

**Mathematics is now first-class, starting in the pipeline rather than in the prompt.** The
ingestion pipeline used to be actively hostile to it: `chunk_pages` joined every page on `" "`, so
a display equation, a matrix, or a multi-line derivation was flattened into a run-on line *before
the extractor ever saw it* — and the dehyphenation rule in `cleaning.py` silently rewrote a
subtraction wrapped at the margin (`x -\ny`) into the single symbol `xy`. No prompt can recover
information the pipeline already destroyed. `pipeline/math_notation.py` now detects notation
deterministically (LaTeX delimiters, Unicode math from PDF text layers, OCR'd commands); cleaning
masks math before any regex runs, and chunking packs *lines* rather than words and treats a
contiguous math block as atomic — an oversized chunk costs tokens, a bisected derivation costs the
meaning.

- **Typed knowledge graph.** `concepts.node_type` generalizes the node table into the fuller
  ontology (`formula`, `theorem`, `lemma`, `definition`, `proof`, `derivation`,
  `optimization_objective`, `algorithm`) *without* a `knowledge_nodes` rewrite: every pre-existing
  row is a `concept`, which is also the default. `concepts.latex` stores the notation verbatim, as
  the source states it. Entity resolution is gated on matching `node_type` — "Bayes' Rule" and
  "Proof of Bayes' Rule" sit far above the similarity threshold and would otherwise merge,
  erasing the exact distinction the typed graph exists to draw.
- **Mathematical relations.** `derives_from`, `depends_on`, `special_case_of`, `equivalent_to`,
  `introduces_assumption` join the conceptual ones. These are what let the graph answer *why a
  formula has its shape*, not merely what sits near it. On a real MLE lecture the pipeline
  recovers the full chain: likelihood → log-likelihood → least-squares objective → normal
  equations → OLS estimator, plus `introduces_assumption` → invertibility of XᵀX.

**Teaching is now a decision, made before any content is generated.** `generation/strategies.py`
holds 18 strategies across 7 *families* (intuitive, formal, concrete, motivational,
reinterpretation, applied, critical), each declaring when it is coherent at all — a proof sketch
aimed at a student who cannot yet recall the statement teaches nothing, and a derivation of a prose
concept with no mathematics behind it is not a derivation. `generation/strategy_selector.py` then
picks one *deterministically*, scoring node-type fit, student state, and — decisively — penalizing
strategies and families already used on that concept.

This is ordinary code, not an LLM call, and deliberately so: a model asked to "pick something
different this time" has no reliable memory of what it already did, and will produce its third
analogy in a row while sincerely believing it has varied. Same design as the Learning Orchestrator:
named components, no hidden weights, an explanation that is pure serialization of the score.

- **A document is a collection, not one insight** (`generation/opportunities.py`): ingestion now
  pre-generates `OPPORTUNITIES_PER_DOCUMENT` (default 5) deliberately-different opportunities,
  round-robin across the document's highest-degree concepts, excluding strategies already used
  elsewhere in the same document. `GET /documents/{id}/opportunities` exposes the pool.
- **Skip** (`POST /notifications/{id}/skip`) serves the most-different unserved opportunity from
  that pool — no LLM call, so it's instant — and only generates on demand once the pool is spent.
  On real data: `engineering_application → analogy → hidden_assumption → historical_motivation`,
  four strategies across four families. When every angle really is exhausted it says so, rather
  than rewording an explanation to avoid an empty answer.
- **Math micro-lessons** (OPUS Task 6) are expressible because the block palette gained
  `derivation_step`, `proof_step`, `worked_example_step`, `formula`, `geometric_picture` and
  `complexity`, and every block can carry `latex`. Notation now reaches the client; before, it
  never left the backend.

**A real bug this surfaced, fixed here:** the test suite's "never call a real LLM" guarantee was a
convention (each test patched the call sites it knew about), and conventions fail silently in the
most expensive direction — adding the opportunities stage left every existing test passing while
quietly issuing real, billed OpenAI calls. `conftest.py` now forces `LLM_PROVIDER=mock` at the
settings layer for the whole suite, which holds no matter how a module imported the factory.

**Known limitations, stated rather than hidden:**
- LaTeX transcription is only as good as the model doing it. On the MLE lecture, `theta_hat` came
  back as `\theta_{\hat{}}` — malformed LaTeX that renders wrong. The pipeline preserves what the
  model transcribes; it does not validate that the LaTeX parses. A `latex` validation pass (reject
  and retry on a parse failure) is the obvious next step and is not implemented.
- The Wear OS client shows `latex` verbatim in a monospace face — there is no typesetting engine on
  the watch, so `\frac{a}{b}` displays as written rather than rendered. Still strictly better than
  the pre-OPUS behaviour, where the notation never reached the client at all, but it is not
  typeset math.
- Discovered connections and the Curiosity Engine still aren't wired into the orchestrator's
  candidate pool (unchanged from Milestone 3 — out of scope here, not newly broken).
- Skip's diversity is guaranteed across *strategies and families*, which is a proxy for genuinely
  different understanding, not a measurement of it. Whether five different families actually teach
  a given student more than five intuitions is exactly the kind of claim that needs the months of
  real usage `FINAL_STEP` asked for and this sandbox cannot provide.

**Part 10 review — concrete fixes made, not a rubber-stamp:**
- A real bug: the notification "why" answer picked the first factor in a *fixed declaration
  order* within its category, not the most influential one — e.g. could report "time since last
  review" as the reason even when "novelty" had 10x the contribution. Fixed and regression-tested
  (`test_notification_reason.py`).
- A real information-disclosure gap: `/ready`'s failure path echoed the raw DB exception
  (potential file paths/DSNs) to an unauthenticated public endpoint. Now logged server-side,
  generic response to the caller.
- A real APScheduler bug caught before it shipped: `next_run_time=None` would have paused the
  job forever, not delayed its first run — fixed to use `start_date` instead, verified against
  the installed library's actual `add_job` semantics rather than assumed.
- Added `GET /ready` (readiness, distinct from `/health` liveness) and `GET /api/v1/documents`
  (list — the Android history screen needed it and it didn't exist).
- Updated `docs/intelligence-layer-design.md`'s milestone table, which had gone stale (M3's scope
  changed to Connection Discovery per its own later spec doc; notification wiring moved to this
  step) — annotated with what changed and why, not silently rewritten.
- Not fixed, flagged instead: no auth on any endpoint (consistent, documented single-user MVP
  scope since Step 1 — not a new gap introduced now); CORS unconfigured (correctly not needed yet
  — the only browser client is the same-origin dashboard); WearOS/Android network layer has no
  offline retry queue (documented in each README, not silently missing).

## Wear OS visual identity (DESIGN)

A presentation-layer sprint: make the watch look like a premium product without costing a frame.
The rule was explicit — if beauty and responsiveness ever conflict, responsiveness wins.

**A real design system**, so no screen invents its own look: `theme/Color.kt` (neutral near-black
surfaces, one deep-purple accent, a soft-violet secondary), `theme/Type.kt` (hierarchy + reading
comfort), `theme/Dimens.kt` (spacing and corner-radius tokens), and `components/AnkiComponents.kt`
(difficulty badge, progress track, skeletons, empty states, accent dot). Every screen composes from
these, which is what makes the app feel like one product rather than four screens.

**Elevation is a step of surface colour, never a shadow.** On an OLED watch a shadow is both a
rendering cost and a visual lie (there's no light source); a lighter surface reads as "nearer" for
free. Two steps total — a card, and something inset in a card (a display equation).

- **Library cards** now carry what a glance needs: AI title, subject, difficulty badge, concept
  count, a thin progress track, and "% learned". Pressed state is a colour swap, not an animated
  elevation — it lands instantly under the finger.
- **Study screen** builds the hierarchy the doc asks for: *Study Space → teaching type → content →
  actions*. The space title rides in as a nav argument (the library already knows it), so the
  header never goes blank — no API change needed. Display equations sit in a raised, centred inset
  with real breathing room, so the eye finds the mathematics among prose.
- **Skeletons, not spinners.** A skeleton shows the shape of what's coming and stops the list
  jumping when content lands. Deliberately *not* shimmering: a shimmer is an infinite animation,
  which means never letting the frame loop idle — for decoration.
- **Empty states** say what's true and what happens next ("Nothing to study yet / Upload a PDF and
  it becomes a study space here") instead of reading like a failure.

**One deliberate, flagged exception to "keep the backend untouched":** the requested progress
indicator needs data the API didn't expose. `StudySpaceCard` gained a read-only `progress` float —
a projection of mastery the student model already stores, not new business logic — computed for
every space in **one grouped aggregate**, never one query per card. Measured after: the library got
*faster* (5.4 ms → **3.4 ms**), because that same pass replaced other per-card work.

Audited for the effects the doc forbids: no gradients, shadows, continuous animations, or images
anywhere in the module.

## UX & stability polish (CORRECT)

A quality/usability sprint, not a feature one — remove clutter, fix two real defects at the root,
leave the code cleaner.

- **Trimmed the interaction set (Task 1).** "Too easy", "Too difficult", and "Save for later" are
  gone — UI, callbacks, backend mappings, the `_TOO_EASY_RESPONSE_TIME_MS` special case, and their
  two exclusively-about-them tests. What remains is the minimal set that drives learning: *Teach me
  more*, *Another analogy*, *Not relevant*, *Dismiss* (plus Skip). A side effect worth noting: with
  the grading interactions removed, grading now happens **only** through the review contract, which
  is cleaner — the watch chips are engagement signals, not a second grading path.
- **Fixed math rendering (Task 2).** The root cause was never the pipeline (LaTeX is preserved end
  to end) — it was that nothing converted it for a display that can't typeset, so the watch showed
  raw `\hat\theta = (X^TX)^{-1}X^Ty`. New `app/core/latex_render.py` is a lightweight, dependency-
  free, memoized LaTeX→Unicode renderer (`θ̂ = (XᵀX)⁻¹Xᵀy`): Greek, super/subscripts, fractions,
  accents, sums, integrals, matrices, and the probability/optimization/statistics notation the
  sprint lists. It runs at the API boundary on both the dedicated `latex` field **and** inline math
  the model sometimes embeds in prose (`\(...\)`, `$...$`) — the latter was the subtler half of the
  bug. The watch shows the result in a normal proportional face (monospace broke the combining
  accents).

  A second pass hardened it against the leaks live usage exposed: `render_prose` now also renders
  **undelimited** LaTeX fragments models drop bare into sentences (`\sigma^2`, `(y_i - x_i^T
  \theta)^2`) with guards that keep snake_case identifiers untouched; strips markdown artifacts
  (`**bold**`, backticks, bullet dashes → •); fixes `^{\top}` (previously the nonsense `ᵗᵒᵖ`) and
  `\sqrt{...}` → `√(...)`; and pins output to a **watch-safe BMP glyph repertoire** — Plane-1 math
  alphanumerics like 𝔼 and the U+27E8 angle brackets are tofu boxes on most watch fonts, so they
  fall back to `E` and ASCII `< >`. 50 rendering tests. On the watch, display equations sit in a
  quiet rounded inset so the eye finds the formula among prose.
- **Fixed Study Space navigation (Task 3).** "Open a space, go back, open another → nothing
  happens" was a stuck-state bug, not a NavController one: `LibraryViewModel.openSpace` set an
  `opening` flag and never cleared it, so on return every card rendered `enabled = !opening` =
  disabled. The flag describes a transient action, so it's now reset before navigating — the fix
  is one line in the right place, not a workaround. The library ViewModel is retained across the
  back stack (correct), so the state simply had to stop lying about being mid-open.
- **Cleanup (Task 6).** Removed the dead `HomeScreen`/`HomeViewModel` (orphaned when the Library
  became the watch's start destination) and simplified the interaction handler now that no
  interaction carries a response time.

## Study Spaces, precompute-first serving & safe deletion (IMPROVEMENTS)

`IMPROVEMENTS.md` made three changes on top of the FEATURES work: a product reframing (**Study
Spaces**), a hard **performance mandate** (the watch must never wait for AI), and **safe deletion**.

**Uploaded PDFs are now Study Spaces** — one coherent learning context each. The model row stays
`Document` (to avoid churning every API and test that references it), but a Study Space *is* a
document with AI metadata, and its `id` is now a scope key:

- **The graph is scoped per space.** Dedup no longer merges concepts across documents
  (`ConceptResolver(study_space_id=...)`): a "Gradient Descent" in your ML space and one in your
  Optimization space stay separate nodes, because each space is its own context. This also makes
  deletion clean — a concept belongs to exactly one space, so removing a space can never orphan
  another. (Cross-chunk dedup *within* a space still works.)
- **The orchestrator reasons only inside the chosen space.** `select_next(study_space_id=...)`
  filters candidates to that space, so "teach me next" in Linear Algebra never surfaces a
  Probability concept.
- **AI metadata, generated once at ingestion, stored permanently** (`pipeline/study_space/
  metadata.py`): a real title (≤6 words, *"Maximum Likelihood Estimation in Linear Models"*, not
  `mle_lecture.pdf`), one-line description, subject, difficulty, estimated duration, dominant
  topics, and a denormalized concept count. Never recomputed per request — the library must stay
  instant.

**The Study Library** (`GET /api/v1/study-spaces`) is one lightweight card per space (title,
subject, difficulty, concept count, last-studied) — a single indexed query, tiny payload, no
graph or previews. The Wear OS app now opens directly into it; tapping a space calls
`POST /study-spaces/{id}/next`.

**Performance: the watch path makes no synchronous LLM call.** This was the biggest latency win.
`serve_next_notification` ranks candidates deterministically (pure SQL) and serves the
highest-ranked concept that already has a **pre-generated** teaching opportunity in the pool — an
instant DB read wrapped in a notification, no model call. It only falls back to live generation
when the pool is genuinely empty. Measured on the real stack: `POST /study-spaces/{id}/next`
returned a full lesson in **~70 ms**, `served_from: precomputed_pool`. The old
`/notifications/generate` now uses the same fast path. "The professor already knows what to teach
next," rather than "the app is generating something…".

**Safe deletion** (`DELETE /api/v1/study-spaces/{id}`, `pipeline/study_space/deletion.py`) is
split for responsiveness: the request **marks** the space deleted and stamps `deleted_at`
instantly (it leaves the library at once, HTTP 202), then a background task **purges** storage,
chunks, concepts, edges, opportunities, expansions, student-model rows, and notifications in one
transaction that rolls back on failure — so a crash mid-cleanup leaves the space
marked-deleted-and-retryable, never half-gone. Because the graph is space-scoped, "preserve
genuinely shared objects" is automatic: the only shared row is the `User`, which is never touched.

**Already satisfied by earlier passes** (verified, not rebuilt): the teaching-opportunity
abstraction replacing "insight", many opportunities generated at ingestion and served rather than
regenerated, Skip moving to a different strategy each press, math as a first-class citizen, and
"don't connect PDFs just because they share an account" (connection discovery was retired for the
Knowledge Expansion Engine).

**The pool refills itself.** Live measurement caught what the tests couldn't: the pool was only
ever filled at ingestion, so normal use drained it and *every* lesson after that took the ~3s live
path — permanently. Serving now schedules a background top-up when a space's unserved pool drops
below `OPPORTUNITY_POOL_MIN`, guarded so repeated taps can't enqueue duplicate refills, and the job
re-checks the DB so it's safe to schedule speculatively. The scheduler also warms cold spaces each
tick. Two real bugs surfaced while verifying it, both fixed:

- **Concepts fell out of the rotation permanently.** `generate_candidates` only produced its
  "still new" candidate when *no* `ReviewState` existed. But engagement-only signals ("teach me
  more", "another analogy", "skip") create a `ReviewState` that deliberately stays `unknown` — so
  the first tap created a row, the concept then matched no branch, produced **zero candidates**,
  and became invisible to the orchestrator forever. With the grading chips removed, nothing would
  ever have graded it back. The app would have progressively stopped teaching whatever the student
  engaged with most.
- **`database is locked` under concurrency.** The refill held SQLite's single write lock across
  multi-second LLM calls, so a concurrent "teach me next" blocked until the busy timeout and
  failed. Fixed at both levels: generation commits per item (lock held for milliseconds, not
  minutes), and SQLite now runs in **WAL** mode with a real busy timeout, so readers never block on
  a writer — the app's actual shape (one background writer, many short watch reads).

Measured on the real stack, same endpoint that had been taking ~3s: **8/8 requests served from the
pool at ~35 ms, zero errors**.

**Known limitations, stated rather than hidden:**
- A *brand-new* space still takes one live LLM call for its very first lesson, before ingestion's
  pool generation completes. The fallback exists so a cold space works at all.
- Hammering "next" faster than the refill can generate (roughly one tap every 2s) still outruns the
  pool and hits the live path. Realistic study pacing does not.
- The duplicate-refill guard is in-process. With the API and worker as separate containers both
  could schedule one refill each; the job's DB re-check catches that and the second one no-ops, so
  the cost is one wasted COUNT, not duplicate tokens.
- The precomputed opportunity served is the best *available* one for the top-ranked concept, not
  necessarily the exact `content_type` the orchestrator would have generated live — a deliberate
  trade of perfect specificity for zero latency. Skip still guarantees a genuinely different angle.
- Metadata quality is the LLM's; a space whose generation failed shows a cleaned-up filename and a
  zero-ish concept count until re-run. There's no automatic metadata backfill job yet.

## Knowledge Expansion — teaching beyond the notes (FEATURES)

`FEATURES.md` asked for one architectural change on top of the OPUS work: stop treating
"connecting uploaded documents" as the way to deepen learning, and start treating "expanding the
current document with the professor's own expertise" as it. The reasoning is educational, not
technical — as more documents accumulate, cross-document search increasingly manufactures weak,
forced, or accidental overlaps, and that is not how an excellent professor teaches. A great
professor does not thumb through every notebook you've ever written looking for coincidences; they
expand the current lesson from deep subject knowledge.

**The Knowledge Expansion Engine** (`app/pipeline/knowledge_expansion/`) replaces the Connection
Discovery Engine in the continuous loop. For a concept the student is learning, it asks an expert
LLM: *"What valuable knowledge surrounding this topic would an outstanding professor naturally
teach that is NOT written in these notes?"* — hidden intuition, mathematical motivation, a
derivation, the assumptions the result quietly rests on, its failure modes, a geometric or
probabilistic reading, a surprising consequence, a deeper abstraction (21 expansion types in
`types.py`). Each becomes an `ExpansionOpportunity` (one concept, not a pair) that the Teacher
Agent turns into content when it teaches that concept.

The contrast with what it replaces is the whole point:

| | Connection Discovery (old) | Knowledge Expansion (new) |
|---|---|---|
| Unit | a *pair* of concepts from different documents | *one* concept from the current material |
| Source of value | accidental similarity between separate PDFs | the LLM's subject expertise |
| Other documents | scanned for overlap | ignored entirely |
| Degrades as documents pile up? | yes (more forced coincidences) | no |

What stays deterministic (same discipline as the orchestrator): *which* concepts get expanded
(highest graph degree first, fewest-existing-expansions preferred so coverage spreads), dedup by
`(concept, expansion_type)`, and the value floor. What is legitimately the LLM's: the surrounding
knowledge itself — FEATURES.md is explicit that the expertise should come from the model, so unlike
connection discovery (where the LLM only *validated* a deterministic search) it genuinely proposes,
and the engine bounds, filters, deduplicates, and ranks that expertise.

- **Wired in three places.** Ingestion runs an expansion pass as its final, non-fatal stage (a
  concept's very first lesson can already go beyond the source); the scheduler runs it a few times
  a day (replacing the connection-discovery tick); and the Teacher Agent pulls a concept's
  pending expansions into its generation context (replacing the cross-document connection context)
  — so "expand the current document" reaches the student through the same generation path the old
  connections used.
- **API:** `POST /expansions/run` (a pass over the most central concepts), `POST
  /expansions/concepts/{id}` (expand one on demand), `GET /expansions/pending`, `GET
  /expansions/concepts/{id}`, `POST /expansions/{id}/reject`. On real data a single run expanded
  the 3 most central concepts into 12 distinct expansions (hidden intuition, mathematical
  motivation, failure mode, computational interpretation, historical context); a second run
  expanded 3 *different* concepts, never duplicating.
- **`approximates`** joins the mathematical relation vocabulary (FEATURES.md), alongside the
  `derives_from`/`depends_on`/`special_case_of`/`equivalent_to`/`introduces_assumption` from the
  OPUS pass.

**What was already done** (OPUS pass, not redone): mathematics as a first-class graph citizen with
verbatim LaTeX and typed nodes; the strategy-first Teacher Agent that chooses *how* to teach before
generating; Skip producing a genuinely different teaching strategy each press; and the
teaching-opportunity abstraction replacing the single "insight". FEATURES.md restates these; the
implementation from the OPUS section above already satisfies them.

**Deliberately kept, not deleted:** the `connection_opportunities` table, the `/connections` API,
and the four connection-discovery test files. FEATURES.md says cross-document connections should
become "extremely rare", not impossible — so the capability remains reachable on request, just
removed from the automatic loop, rather than destroying working, tested code and its data.

**Known limitations, stated rather than hidden:**
- Expansion quality is the LLM's subject knowledge, and it can be confidently wrong. The engine
  filters on the model's *own* `already_in_notes` and `educational_value` self-assessments and a
  value floor, but does not independently verify that an expansion is correct — there is no
  fact-checking pass. For mathematical claims this matters; a verification step is the obvious
  next addition and is not implemented.
- "Educational value" is the model's estimate, used only for ranking with deterministic
  tie-breaks. It is not calibrated against whether the student actually learned more — that needs
  the real usage data `FINAL_STEP` asked for and this sandbox cannot provide.
- Expansions are generated per concept from its name, summary, and notation, not from the full
  source text of the chunk it came from — so a concept whose summary is thin gives the model less
  to expand from. Feeding the originating chunk text would help and is not wired in yet.

## Wear OS presentation redesign (NEW_DESIGN)

`NEW_DESIGN.MD` asked for a state-of-the-art Wear OS experience: effortless, elegant, fast,
intuitive — with an explicit instruction not to touch the backend, and not to rewrite working
components merely because they aren't aesthetically perfect.

Most of the brief was already satisfied by the DESIGN/WATCH_DESING passes: the design-token system
(`presentation/theme/`), the library-as-home with compact cards, skeletons instead of spinners,
pressed-state feedback by colour rather than animation, purposeful empty states, long-press →
confirm deletion, and an action set already pared back (Too Easy / Too Difficult / Save For Later
were removed long before this pass). Those were verified and left alone. What follows is only what
was genuinely missing or wrong.

**The app now compiles.** The claim that this module was unbuildable turned out to be false — see
`wearos/README.md`. Every change below was verified with a clean `:app:assembleDebug`.

- **Errors no longer leak the backend at the student.** The watch rendered `e.message` directly,
  producing "Couldn't load this — Failed to connect to /10.0.2.2:8000" on a wrist. `UserFacingError`
  maps every failure to calm, non-technical copy plus whether a retry can help, and error screens
  now carry a "Try again" action instead of being dead ends. NEW_DESIGN.MD is explicit that raw API
  failures must never be exposed.
- **A tap that failed used to do nothing at all.** `LibraryViewModel.openSpace` swallowed its
  exception, so tapping a space with the backend unreachable just un-dimmed the card. Silence is not
  an acceptable response to a tap; the failure is now reported inline, without blanking the library.
- **Navigation happened during composition.** `ContentCardScreen` called `onDone()` straight out of
  its `when`, so navigation ran as a composition side effect and re-ran on recomposition. Moved into
  a `LaunchedEffect` — this is the reliability the brief's repeated
  Library → Space → Library → Space test demands.
- **One primary action instead of three.** Every action was an identical purple chip, which is the
  same as having no hierarchy at all. "Another way" now carries the accent alone; the rest are
  secondary.
- **Continue.** The primary journey ends "…skip if desired → continue", but continuing meant going
  back to the library and tapping the same space again. The lesson screen now carries its
  `study_space_id` and reuses the existing `POST /study-spaces/{id}/next` — no API change.
- **Skip no longer flashes a skeleton.** It blanked to a loading state before content served from
  the precomputed pool in tens of milliseconds — a flash of nothing, read as jank. The outgoing
  lesson now stays until the next arrives and crossfades (160ms in / 110ms out), keyed on lesson
  identity so tapping a chip can't restart the animation.
- **Strategy labels stopped shouting.** `HIDDEN_ASSUMPTION` → "Hidden assumption"; the brief rules
  out unnecessary capitalization, and an all-caps label competed with the headline it introduces.
- Semantic labels added to the header, strategy and equation blocks for screen readers.

**Known limitations, stated rather than hidden:**
- **Nothing has been run.** Compiling and packaging is not the same as working. No AVD exists on
  this machine and no device is attached, so no screen has ever been rendered — layout on a round
  display, the crossfade's real feel, Hilt's startup graph and live network behaviour are all
  unobserved. Every visual claim here is a claim about the source, not about a running app.
- **`ProgressScreen` and `SettingsScreen` are unreachable.** Both are registered as routes in
  `AnkiNavHost`, but nothing navigates to either — no screen offers a path to them. They are dead
  UI today. Left in place rather than deleted or wired up: the brief says to avoid inventing
  navigation and adding concepts, so which of the two (if either) deserves an entry point is a
  product decision, not a cleanup.
- The backend base URL is still hardcoded in `di/NetworkModule.kt` (`10.0.2.2:8000`).
- No screenshot, no Compose UI test, and no recomposition measurement — the brief's performance
  section asks for reasoning about bottlenecks, and the reasoning here (no shadows, no shimmer, no
  image loading, lazy lists with stable keys, animation keyed to content identity) is exactly that:
  reasoning, not measurement.

## Independent Study Spaces — removing the cross-subject graph (NEW_STRUCTURE)

`NEW_STRUCTURE.MD` retired a product idea rather than a feature: uploads no longer share one
knowledge base. Each Study Space is an independent subject with its own concepts, learning path,
student model and teaching opportunities, and the system never tries to connect two of them.

**What was deleted, not hidden.** `app/pipeline/connection_discovery/` (7 modules), the
`/connections/*` API, `ConnectionOpportunity`, its schema, and its 34 tests are gone; migration
`e5a8c3d7b201` drops the `connection_opportunities` table (idempotent, with a downgrade that
restores the shape — the rows were derived data from a pipeline that no longer exists, so they are
not recoverable and nothing pretends otherwise). No user learning data is rewritten: concepts,
edges, expansions, reviews and student-model state already belonged to a Study Space through
`Concept.document_id` and are untouched.

**The real leaks, which were not the connection engine.** Retiring that pipeline had already been
done in the FEATURES pass; what remained were quieter paths that still reasoned account-wide:

- `run_knowledge_expansion` selected from *every* concept the user owned. Uploading Probability
  could spend its entire expansion budget deepening Linear Algebra, and whichever space held the
  highest-degree concepts absorbed every scheduler pass while the others were never enriched.
- The scheduler's notification tick called the orchestrator with no space at all, so the queued
  lesson was chosen across all subjects.
- `POST /notifications/generate`, `POST /expansions/run` and `GET /expansions/pending` all had a
  global mode.
- `GET /learning/next` and `/learning/candidates` answered "what should I learn next, anywhere?"

**Scope is now a required argument, not a default.** `generate_candidates`, `rank_candidates`,
`select_next`, `run_knowledge_expansion`, `serve_next_notification` and `generate_notification` take
`study_space_id` positionally. Previously it defaulted to `None` meaning "everything", so a caller
that forgot it got a cross-subject decision silently — an isolation boundary that can be omitted is
not a boundary. The learning path moved to `GET /study-spaces/{id}/learning-path` and
`…/next-decision`; the standalone `/learning/explanation` route is gone rather than re-scoped,
because every breakdown `/learning-path` returns already carries the same components.

**Background jobs are per-space.** The expansion tick iterates Study Spaces and gives each its own
budget; the notification tick picks one space per tick, least-recently-studied first, so the
rotation covers every subject without flooding the queue.

**Study Space home** (§21): `GET /study-spaces/{id}` now returns `progress`, `concepts_mastered` and
`next_concept`, computed from that space's own review states in one pass. `next_concept` comes from
the orchestrator itself, so the overview and the lesson a tap produces can never disagree.

**Wear OS.** The Progress screen is deleted: it rendered account-wide totals from
`/dashboard/summary`, which is the cross-subject view this change removes. Settings went with it —
both were unreachable dead routes. `generateNotification`, `getQueuedNotifications` and
`getDashboardSummary` are gone from the API client for the same reason. Two destinations remain,
both inside one Study Space.

**Isolation is tested, not asserted.** `app/tests/test_study_space_isolation.py` covers concept,
student-model, teacher-context, opportunity, deletion, API and background-job isolation — including
a test that the orchestrator *raises* when asked an unscoped question, so the boundary is enforced
by the signature rather than by reviewer memory. Backend suite: 258 passing. The Wear OS module
compiles clean (`:app:assembleDebug`).

**Known limitations, stated rather than hidden:**
- **`cognitive_load` remains global, deliberately.** It is a recent-error-rate proxy over the last
  10 graded responses regardless of space — fatigue is a property of the student, not the subject,
  which is the kind of genuinely global signal §8 allows. It influences ranking *within* a space and
  never moves a concept between spaces, but it does mean a frustrating Probability session can
  slightly damp the next Linear Algebra lesson. Stated because it is a real cross-space coupling.
- **The web dashboard is still account-wide.** `/dashboard/summary` and `/dashboard/graph` aggregate
  every concept the user owns. Its connection counters are gone, but it remains the one surface that
  shows all subjects at once. It is developer-facing application metadata, not part of the watch's
  learning path — scoping it per space is a follow-up, not something this pass did.
- **The watch does not render the §21 overview yet.** The backend serves `progress`,
  `concepts_mastered` and `next_concept`; the library card shows progress and concept count but not
  "next", because computing it per card would mean one orchestrator run per space and the library's
  whole promise is that it opens instantly (§19).
- **Nothing has been run.** The Wear OS changes compile and package; no AVD exists and no device is
  attached, so no screen has been rendered.
- **A cross-space `ConceptEdge` is still structurally possible.** Edges carry no space column; they
  are safe because they are only ever created within a single document's ingestion. The isolation
  test pins the consequence (candidate pools stay scoped even with a hand-written cross-space edge)
  rather than the schema.

## Share to Anki — the phone as the ingestion surface

Documents don't live in this app. They arrive in Gmail, Drive, Classroom and browser downloads, and
a file picker makes the student leave whatever they're reading, open the companion app, and go find
the same file again. The share sheet removes that: the PDF already on screen is two taps from being
a Study Space.

`android/` now implements it. The manifest had declared the share filter since it was written, but
`MainActivity` never read the incoming intent — tapping "Anki" in the share sheet opened the app and
dropped the document on the floor.

- **Share handling end to end.** `SharedDocuments` parses `ACTION_SEND` and `ACTION_SEND_MULTIPLE`
  (a lecture pack is usually several PDFs), `MainActivity` handles both a cold start and
  `onNewIntent` (sharing again while the app is open), and the upload screen starts immediately on
  arrival — the student already made their choice in the other app.
- **Replay protection.** A share is keyed, so an Activity recreation that re-delivers the same
  intent doesn't upload the same PDF twice. Picking the same file from the in-app picker twice is
  still two uploads, because that one is deliberate.
- **Filenames are preserved.** The upload used to be written to a temp file called
  `upload_<timestamp>.pdf`, and *that* name went to the backend — where it becomes the storage key
  and the Study Space's title when AI metadata generation fails. A library of timestamps is the
  opposite of a library of subjects. The real name now comes from `OpenableColumns.DISPLAY_NAME`
  (a `content://` Uri's last path segment is often an opaque id), sanitized so a provider-supplied
  name can't escape the cache directory.
- **Uploads run sequentially**, not in parallel: the backend serialises writes and each document
  starts an expensive ingestion pass, so firing eight shared PDFs at once would contend for the
  write lock and gain nothing. Each row shows its own state, and "Uploaded" says *building your
  Study Space* rather than implying it's ready.
- **Two runtime blockers fixed that compiling would never have caught.** Android has blocked
  cleartext HTTP since API 28, so every upload to a self-hosted backend would have failed on a real
  device; a network security config now permits it for local addresses only, never globally. And
  OkHttp's 10s default write timeout is shorter than a 20MB textbook on a phone connection — the
  write timeout is now 5 minutes.
- **The backend URL is a build-time setting** (`-PankiBaseUrl=…`) instead of a constant, since
  `10.0.2.2` is the emulator's alias for the host and unreachable from a real phone.

**The module compiles for the first time.** There was no Gradle wrapper in `android/` — that is why
it had never been built — and the first real compile found a latent bug in `AnkiNavHost.kt`
(`Modifier.padding` used without its import) that had been in the source since it was written.

**Known limitations, stated rather than hidden:**
- **Nothing has been run.** `:app:assembleDebug` produces an 11MB APK and the share filters are
  verified present in the packaged manifest via `aapt2`, but there is no AVD and no attached device.
  No screen has been rendered and no upload has actually been performed from a phone.
- **No runtime Settings screen.** The backend URL is fixed at build time, which is fine for the
  developer and wrong for anybody else. A DataStore-backed URL with a rebuildable OkHttp client is
  the follow-up.
- **No background upload.** Uploads live in the ViewModel's scope, so leaving the app mid-transfer
  cancels them. A large PDF shared over a weak connection wants `WorkManager` with retry; the
  current design assumes the student stays on screen for the seconds the transfer takes.
- **Camera scan is still incomplete** — the permission and intent contract are wired, but turning a
  captured bitmap into a shareable Uri is not done. Unchanged by this pass.
- **Still single-user.** `get_or_create_default_user` means every install shares one library. The
  share sheet makes uploading easy for one person; it does not make this multi-user, and auth
  remains the prerequisite for anyone but you installing it.

## One visual identity across phone and watch

The phone app was stock Material 3: default light theme, default `ListItem`, no identity at all,
while the watch had a mature token system. Uploading and studying felt like two unrelated apps that
happened to share a backend.

The watch's design language is now the product's design language. `android/…/presentation/theme/`
mirrors `wearos/…/presentation/theme/` — **the same eleven hex values**, verified identical, because
the identity is carried by exact colour rather than by "roughly the same dark theme": near-black
ground (`#0A0A0B`), charcoal cards (`#161619`), one deep-violet accent (`#8B7CF6`) spent only where
attention is deserved. Corner radii match exactly too — 18dp cards on both, since a radius is a
signature.

What is *re-pitched* rather than copied: spacing is roughly 1.5× the watch's (a 1.2" round screen
claws back every pixel; a phone looks cramped without room), and the type scale steps up for
conversational reading distance while keeping the same weights, tracking and restraint.

Two deliberate departures from phone convention, both in service of the pair:

- **No light theme, and no Material You dynamic colour.** Both are the conventional choice for a
  standalone phone app, and both would undo the point — letting the wallpaper recolour the phone
  would make it look unrelated to the watch on half of all devices.
- **The launch theme is dark too** (`themes.xml` + `windowBackground`). It was
  `Theme.Material.Light`, so the app flashed white before Compose drew its first frame — the
  cheapest possible way to look unfinished.

Also in this pass: a shared component vocabulary on the phone (`AnkiCard`, `ProgressTrack`,
`StatusDot`, `SkeletonBlock`, `MessageState`) mirroring the watch's; skeletons instead of spinners;
document status translated out of backend vocabulary (`processed` → "Ready to study on your watch");
and tabs renamed to how the product talks about itself (Add / Library / Progress).

**Two loose ends from the previous pass, closed:**
- The Dashboard screen had its own hardcoded `10.0.2.2`, so it would have stayed broken on a real
  phone even after the API client became configurable. It now reads `BuildConfig.ANKI_BASE_URL`.
- The `CAMERA` permission was still declared for a "Scan with camera" button that no longer exists
  (it was a stub — the bitmap-to-Uri step was never written). Requesting a permission the app cannot
  use gets an app refused at review and rightly distrusted by users, so it is gone until the feature
  is real.

**Known limitations, stated rather than hidden:**
- **The tokens are duplicated, not shared.** `android/` and `wearos/` are separate Gradle builds
  using different Material libraries (Material 3 vs Wear Material), so there is no module either can
  depend on. The files are mirrored and labelled as such. If they drift, the fix is merging both into
  one Gradle project with a shared `:design` module — a real restructure of two working builds, and
  not something to do pre-emptively.
- **Nothing has been rendered.** Both APKs build clean and the palette parity is verified by
  grepping both token files, but with no AVD and no attached device, no screen has been drawn. Every
  claim here is about the source. "The values match" is checkable; "it looks good" is not, yet.
- This is a consistency and maintainability change, not a scaling one. It makes the product feel like
  one product; it does nothing for the thousand-user path, where auth and Postgres remain the work.

## A readable dashboard, and a curriculum instead of an index

Two complaints, two causes. A 500-page book produced **304 concepts** — every one extraction could
justify — and the learning dashboard drew **every concept the student owned, across every subject, as
one force-directed graph**: 326 nodes and 265 edges, which no screen can display legibly. It was also
the last view in the product still ignoring the rule that each Study Space is an independent subject.

**Fewer concepts, chosen well.** After extraction, a Study Space keeps its most *central* concepts —
the ones the document relates the most other ideas to — up to `MAX_CONCEPTS_PER_SPACE` (40), and the
rest are discarded. Centrality reuses the existing `rank_concepts_by_degree`, so the system has one
notion of what a document is "about", not two. A typical lecture (the MLE notes have 8) is untouched;
only long documents are trimmed. It runs *before* metadata, the first lesson, opportunities and
expansion, so the AI title is built from the concepts that matter and no lesson is ever generated for
one about to be dropped. Discarding is safe at exactly that point because only edges reference a
freshly extracted concept; the tests assert no edge is left dangling and that another space's concepts
can never be touched.

**Progress per subject, no graph.** `GET /study-spaces/{id}/progress` returns how far along one
subject is: three counts (learned / in progress / not started) that always sum to the concept count,
and three lists capped at five — *up next* straight from the learning path, *needs review* from FSRS's
own `due_at` plus anything forgotten, and *recently learned*. The phone's Progress tab is now a native
screen built on it (it used to embed the web page in a WebView), and `/dashboard` in the browser is
rewritten to the same design. The global `/dashboard/graph` and `/dashboard/summary` endpoints had no
remaining consumer and are deleted; a test asserts they stay gone.

Verified in a browser at phone width, which caught a real bug before it shipped: long subject titles
pushed their cards past the screen edge (a CSS grid track defaulting to its content's width instead of
`minmax(0, 1fr)`). Backend: 275 passing.

**Known limitations, stated rather than hidden:**
- **The budget only applies to new uploads.** `Trustworthy Online Experiments` still has all 304
  concepts, because they now carry lessons and expansions that would have to be cascaded away too.
  Re-uploading it applies the budget; trimming existing spaces in place is not built.
- **Centrality is a proxy for importance, not importance itself.** Edges come from concepts
  co-occurring in a chunk, so a foundational idea that a book defines once and then uses implicitly can
  rank low. Forty is generous enough that this rarely matters; it is not guaranteed never to.
- **The phone's native Progress screen has not been seen on a device** — the phone was disconnected
  when it was installed. It compiles; the web version of the same design was verified visually.

## The study streak

A streak on the Progress tab and `/dashboard`: how many days in a row the student has learned
something. Designed against the research rather than against Duolingo's surface:

- **It counts learning, not app opens.** A day counts when at least one lesson interaction happened
  on the watch. The documented failure mode of streaks is "meaningless filler activities just to keep
  the counter alive" — and the phone isn't even where learning happens, so counting its opens would
  build precisely that.
- **Rest days are earned, and capped at two.** Missing a day spends a rest day and the streak
  survives. Duolingo's streak freeze cut churn among at-risk users by 21%, and its experiments found two
  freezes beat one while three were no better than two. Here they are earned — one per seven days
  studied — rather than bought, because a currency and a store would be manipulative and wildly
  off-brand. A rested day keeps the streak alive but never adds to it; only studying does.
- **Days end at local midnight.** Clients send their IANA timezone; a 23:30 session in São Paulo is
  that evening's study, not the next day's. An unknown zone degrades to UTC rather than failing.
- **Today never breaks a streak** — until the day is over it is "at risk", not "missed".
- **No flame, no confetti, no nagging.** `NEW_DESIGN.MD` asks for calm, precise and explicitly not
  gamified, so motivation comes from the number and a five-week strip shaded by *how much* was learned
  each day — a picture of effort, which keeps rewarding real work after the novelty of a counter
  fades. Missed days are drawn deliberately quiet so a gap reads as rest, not a wall of failure.

**Computed, never stored.** Every watch interaction already writes a timestamped `ReviewLog`, so the
streak is a pure function of that history (`app/engagement/streak.py`): no table, no migration, no
state to drift out of sync, and correct retroactively for history that predates the feature.

**It never touches what gets taught.** A streak is account-wide — the one global signal in an
otherwise per-subject system — which NEW_STRUCTURE §8 permits only if justified and kept separate. It
lives in `app/engagement/`, outside `app/pipeline/`, and a test fails if any pipeline module imports
it: a long streak is not evidence of understanding, and the orchestrator must never teach to the habit.

Backend: 295 passing — 15 on the engine's rules in isolation, plus the API, timezone and isolation
tests. The web version was checked visually at phone width, which caught a strip that stretched to
the card and became the hero of the page; it is now fixed-size and quiet.

**Known limitations, stated rather than hidden:**
- **The phone's version has not been seen on screen.** It is installed and compiles; the identical web
  design was verified visually.
- **The streak is computed from full history on every request.** Fine for one student; for many it
  wants a per-day aggregate (one row per user per local day) instead of scanning every review log.
- **Nothing reminds the student.** There is no "your streak is at risk" notification — deliberately,
  since nagging is the anxiety the design avoids. A single, quiet, opt-in evening nudge on the watch is
  the natural next step if retention data says it's needed.
- **No milestone moment.** Reaching 7 or 30 days changes the "next milestone" line and nothing else.

## The watch library mirrors the phone's

The watch opened to a flat list of every document while the phone grouped them into folders, so the
two apps disagreed about the shape of the same library. The watch now follows the phone exactly:
**Library → folder → document → lessons.**

- The top level shows folders first, then any unfiled documents under a quiet "Unfiled" label — the
  same order as the phone. With no folders it looks exactly as it did before.
- A folder is the library screen scoped to one shelf (one `LibraryViewModel`, keyed by `folderId`),
  so the two levels cannot drift apart. Its name replaces "Library" as the screen label: Wear OS has no
  back button to read, only the swipe, so the screen has to say where you are.
- Folders and spaces load in parallel — two round trips in series is a visible wait on a watch radio.
- No new backend: the watch reads the existing `GET /folders` and the `folder_id` already on each card.

**A navigation bug this would have introduced, fixed before it shipped.** Finishing a lesson popped
the back stack to `Routes.LIBRARY` — correct while the library was flat, but with folders a lesson
opened inside "Stats" would finish by dropping the student at the *top* of the library. A follow-up
lesson now replaces only the current one, and finishing steps back exactly one screen, to wherever the
lesson was opened from.

Also fixed: deleting the last unfiled document flipped the whole library to "Nothing to study yet",
hiding folders that still held documents.

**Known limitations:** compiles and is built against the current backend address, but has not been run
on the watch — it was not connected. Folders can only be created, renamed and filled from the phone;
the watch reads them. That is deliberate (typing a folder name on a 1.2" screen is not a real
workflow), but it is a limitation.

## The streak on the watch

One swipe left from the watch's library: the same study streak the phone shows, from the same
`GET /streak` endpoint, with the same rules and the same restraint.

- **A horizontal pager on the home screen only.** That is how Wear OS lays out sibling pages, so the
  gesture needs no explaining — and it cannot collide with going back. Swipe-*right* is the system
  dismiss gesture, and the pager exists only on the start destination, where there is nothing to
  dismiss to. Inside a folder or a lesson it is gone and swipe-right still means back.
- **Page dots** (`HorizontalPageIndicator`) are the only signal the second page exists; without them it
  would be a feature most people never find.
- **Seven days, not five weeks.** A 35-cell grid on a 1.2" round screen is unreadable. The watch shows
  this week with weekday initials — the slice that answers the one question asked at a glance. Centred
  throughout, since left-aligned content runs into a round bezel.
- **Refreshes when it comes into view**, so studying a lesson, returning and swiping over shows today
  as done immediately — while keeping the last value on screen, so the swipe never lands on a skeleton.
- The watch palette gained `success` (`#6FCF8B`), which only the phone had; the two palettes are back to
  twelve identical values.

**Known limitation:** compiles, but has not been run on the watch — it was not connected.

## Native Wear OS polish

The watch app was missing the pieces every native Wear OS app has. These are conventions, not taste,
so they were added without waiting for a visual check:

- **The time, along the top of every screen** (`TimeText` in a shared `AnkiScaffold`). The one thing a
  watch must never hide — an app that covers it has taken the watch away from its owner. It scrolls
  away while reading, so it never sits on top of a lesson, and returns at the top of the list.
- **A scroll indicator** (`PositionIndicator`) — the curved bar on the right edge. On a round screen
  with no visible scrollbar it is the only way to tell how much of a lesson is left.
- **Bezel and crown scrolling** (`rotaryScroll`). On a Galaxy Watch the bezel is the primary way to
  scroll; dragging a finger across a 1.2" lesson covers the text being read. Rotary events go to
  whatever has focus, so on the home pager only the *visible* page claims it — otherwise the hidden
  page could win focus and the bezel would scroll a list nobody can see.
- **Centred headers.** A left-aligned label at the top of a round screen is clipped by the bezel.
- **Immediate tap feedback.** Tapping a document disabled every card and showed nothing until the
  lesson arrived — most of a second on a watch radio, which reads as "did it register?". The tapped
  card now says *Opening…* at once.

**Not added: a vignette.** Wear apps often fade content at the top and bottom edges, but
`WATCH_DESING.md` ruled out visual effects, and `MainActivity` documents that decision. This pass is
about function, not decoration.

**Each lesson owns its frame.** The scaffold sits inside the lesson crossfade, alongside the lesson's
own list state, so every lesson — including "Another way" — starts at the top rather than inheriting
the previous one's scroll position.

The lesson screen's reading typography — paragraph splitting, reading insets, gentler edge scaling,
balanced headline breaks — was reworked outside this session. This pass only wrapped it in the frame
and added the bezel; that work is untouched.

**Known limitation: none of this has been seen.** It compiles against Wear Material 1.3, but there is
no emulator image on this machine and the watch was not connected. The risk is layout, not logic —
for example, whether the centred header clears the time on a 40mm screen.

## The streak, gamified

The user asked for the streak to be *more* gamified — explicitly, to make students stick. That
reverses the "no flame, no confetti" line `NEW_DESIGN.MD` drew for the first version, and it is their
call: this section supersedes it. Each mechanic was picked because retention data supports it, and the
original rules (learning-not-opens, earned rest days, local midnight) are unchanged — 15 existing
engine tests still pass untouched.

- **A flame that evolves** — ember (1+ days), blaze (7+), gold (30+), legend (100+), grey when out.
  The tier is decided server-side (`flame_tier`) so phone, watch and web always draw the same flame.
  The first change is at 7 because a week-plus streak is where Duolingo saw drop-off fall sharply
  (more than half their DAU held 7+ day streaks once they optimised for it).
- **A daily goal ring**, separate from the streak. One lesson keeps the streak; the ring asks for
  1 / 3 / 5 / 10 (Casual / Regular / Serious / Intense, default 3) and fills as you go. Keeping them
  apart means an ambitious goal can never cost a streak. Daily goals/quests lifted Duolingo's DAU 25%;
  a nearly-closed ring pulls harder than a number (the goal-gradient effect behind Apple's rings).
  On the watch the ring is the screen's own edge — an arc round the bezel, gapped for the time and the
  page dots.
- **Streak repair.** Miss one day with no rest day to cover it, and doing 3 lessons the next day
  forgives it. Breaking a streak is the moment users leave (40% lower 30-day retention after a break);
  letting them earn it back within 48h recovered 18% of those who would have churned. It costs effort,
  never money, reaches back exactly one day, and rest days are spent first. While the offer is open
  the streak shows honestly as broken, with "Win back your 12-day streak · 1 of 3" and a countdown.
- **XP and levels that only go up.** 10 XP per lesson; levels cost progressively more (first session
  levels you up; titles from Curious to Sage). The counterweight to loss aversion: a broken streak
  costs the run, never the record.
- **18 achievements** in three tiers. Mostly *learning* badges (lessons, concepts learned, a 10-lesson
  day) because badges for doing the core thing retain better than badges for showing up; tiered
  because retention rises with achievement difficulty; locked ones show a progress bar (Zeigarnik).
  Plus streak badges and habit ones — early bird, night owl, perfect week, comeback, saved-it.
- **A celebration, once.** Newly earned achievements come back `new`; the phone and web play a burst
  + medal pop (+ haptic on the phone), one at a time, and only after the last is dismissed call
  `POST /achievements/seen` — so leaving mid-way means seeing them again, never missing them, and no
  device celebrates twice. The watch shows a "new badge" chip but never consumes it.
- **Evening urgency, only in the evening.** "…keep your 4-day streak · 3h 12m left" appears after
  18:00 local, when it's useful (Duolingo's streak-saver reminders are late-night for this reason).

**Farm-proof.** A *lesson* is a distinct content item per local day — tapping "another analogy" five
times on one card is one lesson, one 10 XP, one tick of the ring (tested).

**Storage.** Still no streak table. `users.daily_goal` and an `achievements` table (key, unlocked_at,
seen_at) were added (migration `a9d3f1c7e2b4`, round-tripped up/down/up). Achievements are stored
because a badge, once earned, must survive its count dropping (deleting a space deletes its reviews),
and because "celebrate once" needs memory. Everything else is still a pure function of `ReviewLog`.

**Still outside the pipeline.** `levels.py`, `achievements.py` and `history.py` sit beside
`streak.py` in `app/engagement/`; the structural test still forbids any pipeline import of it.

Backend: 317 passing (+22: repair in six cases, goal-vs-streak, flame tiers, levels, stats, the
achievements API's new→seen cycle, preset validation, and the anti-farming rule). Web checked
visually at phone width in three states (no streak; 12-day blaze with goal met; repair offer). Phone
installed on the real device: the celebration played and all five of this account's achievements
were dismissed and recorded as seen server-side. Both Android modules build.

**Known limitations, stated rather than hidden:**
- **The watch version has not been seen.** It compiles; the watch was not connected. The edge ring's
  gap angles were chosen by arithmetic, not checked against a 40mm screen.
- **The phone's streak card has been seen only behind the celebration dialog**, and one frame of the
  medal mid-pop. The dialog's final state and the goal picker are unverified on device.
- **`GET /achievements` writes.** It records newly earned badges the first time it observes them —
  pragmatic (no pipeline hook, which the isolation rule forbids), but a GET with a side effect. The
  clean version is an engagement listener on review submission.
- **No push reminder yet.** The evening countdown shows only when the app is open. A streak-saver
  notification on the watch (Duolingo's highest-value reminder) is the obvious next step.
- **Still computed from full history per request** — now twice per Progress load (streak +
  achievements). Fine for one student; for many it wants a per-user per-day aggregate.
- **No social layer.** Leagues/leaderboards drove Duolingo's largest engagement gains, but this is a
  single-user MVP with no auth; they need real accounts first.

## Readable lessons on the watch

The student reported that lesson text on the watch was hard to read and not centred. That was true,
and for the first time it could be *seen*: `LessonRenderTest` now renders the lesson screen on the
JVM (Robolectric) on a 216dp round screen — a 40mm Galaxy Watch — so the before and after below were
compared as images, not guessed at.

What was wrong, on screen: every line was start-aligned, so lines near the top and bottom of the
circle ran into its curve and the column sat visibly left of centre; the space title was cut mid-word
under the clock; paragraphs ran to seven lines and one 220-character sentence to ten; section labels
were small captions that read as more text; and fractions broke across lines at the slash.

- **Centred, in short units.** Wear OS guidance is to centre short text and start-align long text,
  so the lesson is cut short enough to centre: paragraphs are ~120 characters (was 170, about four
  lines centred), with balanced line breaks so a centred paragraph's edges stay even.
- **A very long sentence breaks once**, at the clause boundary nearest its middle (`;`, `:`, or a
  comma before *which / but / and / because…*). Never inside brackets, never leaving a scrap under
  40 characters, and a sentence with no such boundary stays whole. Tested on the real sentence.
- **Header and headline centred**; a long space title ends in an ellipsis; a short violet rule marks
  where the lesson starts.
- **Section labels are pills** ("Picture it", "Derivation", "Think about it") — landmarks you can
  find while scrolling.
- **Question cards are paragraphed inside**, so a long reflection is no longer a 13-line block.
- **Edge scaling 0.92 → 0.84**: lines near the top and bottom now shrink enough to fit the curve.
  The old value was chosen to stop long paragraphs collapsing mid-read; short ones don't.
- **Fractions stay on one line** — an invisible word-joiner after each `/`.
- **Action chips have centred labels**, matching the column above them.

**A backend bug found on the way.** Real lessons showed `∏ᵢ₌₁ⁿ frac1√(2πσ²)`: `\frac{1}{\sqrt{…}}`
never matched as a fraction because its argument contains braces, and the leftovers were stripped to
`frac1`. Fractions and roots are now resolved together, innermost first, until nothing changes; the
short form `\frac12` works; and an already-bracketed part isn't bracketed twice. Rendering happens
when a lesson is served, so the lessons already queued were fixed too (checked: `1/√(2πσ²)`).

Tests: backend 323 passing (+6 on nested fractions and roots); watch 15 passing (+5 on sentence
breaking and fractions, +1 render test). The watch APK builds.

**Known limitations, stated rather than hidden:**
- **Rendered, not run.** The images come from Robolectric's native-graphics renderer on the JVM — real
  Skia text layout at the watch's size and density, but not the watch itself. The watch was not
  connected, so this build is not installed on it.
- **The render test asserts only that lessons render.** Whether they read well is judged from the
  PNGs by a person; there are no golden-image comparisons.
- **Text crossing the very top or bottom of the circle is still clipped while scrolling** — inherent
  to a round screen; the reading position (the middle) is always clear.

## The streak page on the watch, as a glance

Rendered first, in the five states a student meets (no streak, a young streak, a long one with the
goal met and a badge, a repair, a three-digit legend), with the pager's dots drawn where the pager
draws them. What that showed: **nothing fit on one screen** — the level line ran under the page dots
and the page always needed scrolling; **the scroll indicator was drawn on top of the goal ring**,
two arcs in the same place; and a zero-day streak said only "Start a streak today".

- **A glance, then detail.** The first screen needs no scrolling and holds what a glance is for:
  today's goal count (labelling the ring), the flame and number, the personal record, one status
  pill, and the week. Below the fold, for the bezel: a new badge, the next milestone, the level, rest
  days. A gap before the fold keeps the glance clear of the page dots.
- **One status pill, coloured by meaning** — green done ("Goal complete", "Streak safe · 2 to
  goal"), ember at stake ("Keep it alive today", "Win back 12 days · 1/3"), violet an invitation
  ("Start a new streak").
- **The record pulls.** "day streak · your best yet" in the flame's colour while you're on your best
  run; otherwise "best 12" — the number to beat.
- **Next milestone on the watch** (bar in the flame's colour, "14 days · 2 to go"); the watch DTO
  gained `last_milestone` for it.
- **No position indicator on this page** — the goal ring owns the edge (`AnkiScaffold` gained
  `showPositionIndicator`). The page opens centred on the record caption, so the scaffold also gained
  `timeAnchorItem`: without it the time read the opening position as "scrolled" and hid itself.
- **A badge chip that says what it is** — "NEW BADGE" over the title, in the medal's colour.

`StreakRenderTest` (parameterised, one fresh screen per state — swapping states inside one
composition left each new list pre-scrolled) joins `LessonRenderTest`; the drawing plumbing they
share is `RenderHarness.kt`. Watch tests: 20 passing. The APK builds.

**Known limitations, stated rather than hidden:**
- **Rendered, not run** — Robolectric on the JVM, at the watch's size and density. The watch was not
  connected, so this build is not on it.
- **Over-goal days read "4/3 TODAY"** — honest, and the convention activity apps use, but a fraction
  above one can look odd at first glance.
- **No Wear OS Tile yet.** A streak tile in the watch's tile carousel — visible without opening the
  app — is the most watch-native next step.

## Rest days, no longer shown

The student didn't like the rest-days counter, so it is gone from all three clients — the two pips
and "Rest days · next in 7" on the phone's streak card and `/dashboard`, and "Rest day in 4" on the
watch's streak page. The phone and web footer now holds only "Best · N days".

Only the UI changed. The rule itself is untouched: one rest day earned per seven studied, at most two,
spent automatically to cover a missed day (`app/engagement/streak.py`). A covered day still appears in
the activity strip as a hollow square, because that is history rather than a counter.

Verified: phone and watch build; watch tests 20 passing, with the streak render checked (the detail
below the fold now ends at the level); `/dashboard` checked in the browser; backend 323 passing.

**Known limitation:** with the counter gone, nothing explains why a missed day sometimes doesn't break
the streak — the hollow square is the only trace. If that ever confuses, the honest fixes are a one-line
tooltip on that square, or removing the rule as well.

## Navy, cream and coral

A new palette across all three clients, tried on a branch first: navy `#14213D` is the ground (cards and
buttons are lighter steps of it), cream `#F4EDE0` the text, coral `#FF6B5B` the one accent, replacing the
violet. The blaze flame tier keeps its violet so it stays distinct from ember. The week strip's studied
days are three solid shades of coral rather than faded coral, which over navy turned a muddy mauve, and
danger moved to `#F0606A` so it clears 4.5:1 on navy. Measured contrast on navy: text 13.7:1, secondary
text 7.3:1, coral labels 5.7:1, button labels 9.8:1. The previous palette is commit `c6c5a83`.

The watch render tests now paint the theme background the way `MainActivity` does; they used to draw on
the window's default black, which hid the ground colour.

## The watch lesson: swipe left for the next card

Swiping left on a lesson is Continue — the next card, as in a flashcard deck. Only a leftward drag is
claimed, so swiping right still closes the lesson and a vertical drag still scrolls; a drag shorter than
48dp springs back. "Another analogy" is removed: it overlapped "Another way". `LessonSwipeTest` covers
swipe left, swipe right, scrolling, a short drag, and a swipe while the next card is loading.

Verified: phone and watch build; watch tests pass; watch screens checked in the renders; `/dashboard`
checked in the browser with real data.

**Known limitations, stated rather than hidden:**
- **Not seen on a device.** Neither the phone nor the watch was attached when this was built, so the
  palette and the swipe were checked in renders and tests only.
- **Code comments still say "violet"** in places, describing the old accent.

## Accounts, the watch signed in by a code, and per-user limits

Every user shares one AI provider key, so before the app can have more than one user it needs to
know who is asking, keep their data apart, and cap what each one can spend.

**Sign-in.** Email and password, created in the phone app (`POST /api/v1/auth/signup`, `/signin`,
`/signout`). Passwords are hashed with scrypt from the standard library; each signed-in device gets a
random token of its own, stored on the server only as a SHA-256, so any device can be signed out
from the phone and a password change signs out every other device. A device stays signed in while it
is used at least every 60 days. Ten wrong passwords lock that email for 15 minutes. The web pages
(`/dashboard`, `/upload`) sign in through a small shared `/auth.js`.

**The watch never types.** Signed out, it shows a six-character code. You type it into the phone
(Account → Your watch), and the watch — polling with a secret only it holds — collects its own
session. Codes last ten minutes and are replaced on the watch by themselves.

**One user never reaches another's data.** Every route that takes an id checks it belongs to the
signed-in user and answers 404 otherwise — several (a document, its concepts and insights, a
notification, an expansion) didn't check at all, which was harmless with one user. A test sweeps
every API route and fails if any answers a signed-out request.

**Per-user limits** (settings; 0 = unlimited): 10 uploads per rolling 30 days, 200 lessons per
rolling day, 25 MB per file. A refusal is a 429 with a sentence the phone and watch show as-is ("You
can upload again in 3 days"). Deleting a space doesn't refund its upload — its AI work was already
paid for. Background jobs (expansion, pool warming, notifications) now run per user, and only for
users seen in the last 14 days.

**Deleting an account** (Play requires it): Account → Delete account, password confirmed. Every
device is signed out at once; the data is purged in the background.

**Forgot password:** "Forgot password?" on the phone's sign-in screen emails a six-digit code (15
minutes, five guesses, single use, stored hashed); typing it with a new password signs every other
device out. Asking for a code answers the same whether or not the email has an account. Email goes
through `EMAIL_BACKEND`: `console` (default) writes it to the server log — read the code with
`make logs` — and `smtp` sends it through any provider (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`,
`SMTP_PASSWORD`, `EMAIL_FROM`).

**Your existing library** belonged to `default@local`, which nobody can sign in as. After signing up
in the phone app, run once: `make claim EMAIL=you@example.com`.

Verified: backend 359 passing (36 new); phone and watch build; watch tests pass, with the pairing
screen checked in its render; the full flow — sign-up, pairing a watch by code, account deletion
cutting the watch off — run live against the real server with a throwaway account, then deleted.

**Known limitations, stated rather than hidden:**
- **The watch pairing hasn't been run on the watch itself** — it was rendered and the API flow was
  run live; the phone's sign-in and sign-up were used on the real phone.
- **No real email provider is configured.** Reset codes go to the server log until `EMAIL_BACKEND=smtp`
  is set up with a provider.
- **Sign-in throttles see one address behind Docker or a proxy** — every client arrives from the same
  gateway IP, so the per-address limits are shared until the server trusts `X-Forwarded-For`.
- **Throttles are in memory**, per API process — right for one instance, not for several.
- **Tokens are in the apps' private storage**, not the Android Keystore.
- **The existing library is moved by a command** (`make claim`), not in the app.

## Getting ready for Google Play: complete accounts, public pages, and light release builds

Asked for: a review before launch — the app working smoothly and lightly, and sign-in that gives
students every kind of self-service support they might need.

**Accounts, completed.**
- **Confirm your email.** Sign-up emails a six-digit code (`email_verifications`, hashed, 30 minutes,
  five guesses); the Account tab shows "Confirm your email" until it's typed. Unconfirmed accounts
  work normally — the point is catching a mistyped address while its owner can still fix it. A
  password reset confirms the email too, since the code arrived in that inbox.
- **Change email** asks for the password, sends a code to the *new* address, and only moves the
  account when it comes back; the old address is told. An address someone else claimed in the
  meantime is refused.
- **Edit name**, **sign out everywhere else**, and **download my data** (`GET /account/export`, one
  JSON file saved through the system "save as" sheet — no storage permission).
- **Weak passwords refused**: the most common breach-list passwords, one repeated character, and
  passwords containing the email's name part.
- **Security emails**: password changed, email changed (to the old address), account deleted.
- **Signed out without asking** (password changed elsewhere, device removed, idle 60 days): the
  sign-in screen now says why, instead of the app silently showing it.
- **Sign-in screen**: autofill hints, so Google Password Manager and others offer and save the login;
  the code field hints "check spam"; sign-up states the Terms and Privacy policy with links; "Trouble
  signing in? Get help" for the people who most need it and can't reach the Account tab.
- **Account → Help**: help center, a pre-filled support email (app version, phone, Android version and
  account — nothing sent until the student presses Send), privacy policy, terms, and the app version.

**Public pages** (`app/web/pages.py`), served by the API, no sign-in, no third-party scripts:
`/support` (FAQ: forgotten password, missing codes, lockouts, watch sign-in, lost device, limits,
export, deletion), `/privacy`, `/terms`, and `/delete-account` — the web deletion form Google Play
requires for any app with sign-up (`POST /api/v1/auth/delete-account`, email + password, throttled).
Names come from `APP_NAME`, `SUPPORT_EMAIL`, `OPERATOR_NAME`, so a rename is configuration.

**Lighter, faster builds.**
- Phone moved to the watch's toolchain (Gradle 9.4.1, AGP 9.2.1, Kotlin 2.2.10, Hilt 2.57.2) with
  Compose BOM 2025.08. Targets: phone **API 36**, watch **API 35** — Play's floor from Aug 31, 2026.
- Release builds run R8 with resource shrinking: **phone 12 MB → 1.5 MB, watch 21.6 MB → 2.0 MB**.
- JSON adapters are generated at compile time (`@JsonClass` + moshi-kotlin-codegen) instead of
  Moshi's reflection adapter, so kotlin-reflect is gone and the first request is faster.
- Removed unused CameraX from the phone; HTTP logging only in debug builds; phone screens collect
  state only while visible (`collectAsStateWithLifecycle`).
- Cloud backup is off on both apps: the only local data is the session token, which must not be
  restored onto another device. The watch now refuses cleartext HTTP in release, like the phone.

### Releasing

Put these in `~/.gradle/gradle.properties` (never in the repo):

```properties
ankiReleaseBaseUrl=https://api.your-domain/
ankiKeystore=/path/to/upload-key.jks
ankiKeystorePassword=…
ankiKeyAlias=upload
ankiKeyPassword=…
```

then `./gradlew :app:bundleRelease -PankiVersionCode=N -PankiVersionName=1.0.N` in `android/` and
`wearos/`. A release build stops with an error if `ankiReleaseBaseUrl` is missing or isn't https.

### Known limitations

- **Not run on a device.** The phone and watch weren't attached during this pass: both apps compile,
  release builds shrink cleanly, and the backend flows were checked live against Docker (sign-up →
  code → confirmed, export, weak password, web deletion), but the new Account and sign-in screens
  have not been seen on the phone.
- **The name and package ids.** "Anki" is a registered trademark, and the application ids
  (`com.anki.companion`, `com.anki.wearos`) are permanent once uploaded to Play — pick the new name
  and ids before the first upload.
- **No real email yet.** Codes go to the server log until `EMAIL_BACKEND=smtp` is configured; without
  it, nobody can confirm an email or reset a password in production.
- **The privacy policy and terms are a plain-language draft** written from what the code does. Have
  them read by someone qualified for the countries you launch in before relying on them.
- **No Sign in with Google.** It needs an OAuth client in Google Cloud for the final package name
  and signing key, so it waits for the rename.
- Throttles are in memory, per API process (unchanged).

## Back to near-black and violet, refined

The navy, cream and coral trial is undone: the phone, the watch, the web dashboard, the sign-in card,
the upload page and the public pages are near-black with the violet #8B7CF6 accent again, as before
it. Refined on the way back rather than restored byte for byte:

- The neutrals carry a faint cool cast (ink #0B0B10, card #16161D, raised #1F1F28) so the greys
  share the violet's temperature instead of sitting beside it as unrelated grey.
- Secondary text is brighter: #A3A2B3 is 7.2:1 on a card (was 6.5:1).
- The week strip's studied days are solid violet steps (#3B3470 / #5A4CB0 / #8B7CF6), kept from the
  coral trial's lesson that a faded accent over a dark ground turns muddy.
- Danger is #F0717A (6.3:1 on a card); primary buttons keep near-black labels on violet (5.9:1).
- The phone's launcher icon lost its leftover blue (#86B6EF on #104281) and now matches the watch's
  violet on near-black.

### Known limitations

- Seen on the watch through the render tests and on the web in a browser; the phone screens were
  compiled but not seen, as no phone was attached.

## The app is called Palmful

The name changes from Anki, a registered trademark, to **Palmful**, with its logo: a palm tree cut out
of a violet disc on a light ground (`backend/app/static/favicon.svg` is the master copy).

- **App icons** on the phone and the watch are generated from that logo's geometry
  (`res/drawable/ic_launcher_foreground.xml`), with the disc inside the adaptive icon's safe zone so no
  launcher mask clips it, and a monochrome layer so Android 13+ themed icons show the palm.
- **Names** students see say Palmful: the launcher label, "Add to Palmful" in the share sheet, screen
  headers, the sign-in screen (which now shows the mark), the watch, the web dashboard, the upload page,
  the public pages and emails (`APP_NAME` now defaults to Palmful). The web pages use the mark as their
  favicon.
- **Application id `com.palmful.app`** for both the phone and the watch. It is permanent once uploaded,
  and one Play listing needs the phone and watch apps to share it; the watch's versionCode is offset by
  1,000,000 so the two builds never collide. Kotlin packages (`com.anki.companion`, `com.anki.wearos`)
  are unchanged, since users never see them.

### Known limitations

- The new id installs as a separate app: on a device that had the old build, the old "Anki Companion"
  stays until it is uninstalled, and the new app asks to sign in again.
- The repository, folders and Kotlin packages still say anki; only what users see was renamed.
- The watch icon was rendered and compiled but not seen on a watch.
