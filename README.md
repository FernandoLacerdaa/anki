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

## Connection Discovery Engine (Step 4 Milestone 3)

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
