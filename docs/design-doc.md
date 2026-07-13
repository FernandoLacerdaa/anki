# AI Learning Companion — Design Doc & MVP Scaffold Plan

## Context

`/Users/fernandodantas/Desktop/anki` currently contains only `Claude_Master_Prompt_AI_Learning_Companion.md`, a vision doc for an "AI learning companion" whose primary interface is a Samsung Galaxy Watch (Wear OS). The doc explicitly optimizes for *mental-model construction* rather than flashcard recall: every uploaded document becomes a knowledge graph of concepts, each with ~30 dimensions (definition, intuition, formula, historical motivation, misconceptions, etc.) and ~26 possible content types (recall, deep question, analogy, counterexample, connection, ...). The doc's own "FINAL REQUEST" section asks for a full pre-code analysis (critique, architecture, DB, knowledge graph, AI pipeline, notification engine, learning algorithm, Wear OS UX, risks, MVP/V1/V2/V3 roadmap) before any implementation begins — that request is what this plan fulfills, plus a concrete MVP scaffold to execute afterward.

Four constraints the user set explicitly:
1. This plan should end with a design doc **and** kick off an MVP scaffold (not full implementation).
2. AI backend must be **provider-agnostic** (swap Anthropic/OpenAI/local via config, not hardcoded).
3. MVP runs **locally** (FastAPI + SQLite + Docker Compose) but the architecture must be **cloud-ready by config change, not rewrite** (twelve-factor: infra behind adapters, config via env vars).
4. Wear OS app is an intentionally **thin client** — zero business/AI logic on-device, pure presentation layer over REST; backend owns all intelligence/scheduling/personalization. Wear OS dev environment setup is a one-time prerequisite, not the focus.

Everything below was synthesized directly from the master-prompt doc plus a dedicated architecture-design pass, then reconciled against these constraints.

---

## 1–3. Philosophy, Critique, Improvements (condensed)

**Philosophy is sound**: it maps to real cognitive-science mechanisms — retrieval practice/spacing, elaborative interrogation, interleaving, schema theory, dual coding. Keep it.

**Where the doc overreaches:**
- Exhaustive 30×26 generation per concept is a combinatorial trap — mostly unused, generic content, and it defeats personalization (a static warehouse can't adapt to *this* learner).
- "AI continuously traverses the graph to generate insights" has no trigger, value function, or stopping rule as stated.
- No concept dedup story across overlapping documents, no hallucination/grounding story, no cold-start design.

**Improvements adopted into the design:**
1. **JIT (just-in-time) generation** instead of precompute — generate a concept's dimensions/content types lazily, only when the scheduler actually decides to teach that angle next; cache in `content_items`.
2. **Explicit scoring function** ("what's most valuable right now") replacing vague "graph traversal": combine FSRS retrievability, graph centrality, misconception recency, interleaving/spacing, and a novelty budget. Tunable weights.
3. **Grounding tags** on generated content: `grounded` / `inferred` / `general_knowledge` — makes hallucination auditable.
4. **Embedding-based concept dedup/merge** at ingestion, before creating new nodes.
5. **Free-text/voice "explain it back" response type** (V1) — the doc's own Feynman/Challenge/Why-Question types can't be graded by 4 buttons alone.
6. **Weekly digest** via cheaper batch generation — decay risk, new connections, mastery trends.

---

## 4. Architecture

Every infra dependency sits behind a small interface + config-driven factory, so swapping SQLite→Postgres, local FS→S3, inline→Redis+RQ, or Anthropic→OpenAI→local model is an env-var change, never a business-logic change.

```
Wear OS (Kotlin/Compose) ──REST──▶ FastAPI (api)
                                       │
                    ┌──────────────────┼───────────────────┐
                    ▼                  ▼                   ▼
              DB (SQLAlchemy)   Object Storage        Task Queue/Scheduler
              SQLite→Postgres   Local FS/MinIO→S3     inline→RQ+Redis
                    │
                    ▼
        LLMClient / EmbeddingClient (Anthropic | OpenAI | local, via adapters)
```

- FastAPI (async) + SQLAlchemy 2.0 + Alembic + pydantic-settings.
- `LLMClient` Protocol: `generate(request) -> GenerationResult`, `generate_structured(request, json_schema) -> dict`. Adapters: `AnthropicLLMClient`, `OpenAILLMClient`, `LocalLLMClient` (OpenAI-compatible local server, e.g. Ollama/vLLM) — selected via `LLM_PROVIDER`/`LLM_MODEL` env vars through `get_llm_client()`.
- `EmbeddingClient` Protocol, default local `sentence-transformers` (no vendor lock, no per-call cost).
- `ObjectStorageClient` via `boto3`, pointed at MinIO locally or real S3/R2 in cloud — same code either way.
- `TaskQueue`: `inline` implementation for MVP, `rq` (Redis-backed) for later — same interface.
- `CacheClient`: in-memory dict for MVP, Redis later.
- Structured logging to stdout, all config via env vars, stateless API processes.

## 5. Database (conceptual)

`users`, `documents`, `document_chunks` (page-anchored, for citation), `concepts` (with `merged_into_concept_id` for dedup), `concept_dimensions` (sparse, JIT-populated, tagged with grounding), `concept_edges` (typed adjacency), `content_items` (cached generated cards), `review_state` (FSRS state **per user+concept**, not per card), `review_logs`, `misconceptions`, `notifications_queue`.

## 6. Knowledge Graph

Relational adjacency table (`concept_edges`), not a dedicated graph DB — sufficient at hundreds-to-low-thousands of concepts via recursive CTEs/joins. Edge types cut to 5 for MVP: `prerequisite`, `generalizes`/`specializes`, `sibling`, `application`, `contrasts`. Dedicated graph DB (Neo4j/AGE) is an explicit deferred V2+ decision, not a default.

## 7. AI Pipeline (per uploaded document, background job)

1. **Parse** — text-layer PDFs via `pypdf`/`PyMuPDF`; scanned pages fall back to local Tesseract by default, behind a `DocumentParserClient` abstraction (`OCR_BACKEND=tesseract|llm_vision`) so an LLM's native document understanding can be swapped in later.
2. **Chunk** — semantic, page-anchored (~500–1000 tokens).
3. **Extract concepts** — structured-output LLM calls → candidate concepts + summaries + dimension seeds.
4. **Dedup/merge** — local embeddings + cosine similarity vs. existing concepts; above threshold triggers a cheap LLM adjudication call, not blind auto-merge.
5. **Infer graph edges** — LLM proposes typed edges between new/existing concepts.
6. **Persist + initialize FSRS state** per new concept.

JIT content generation is explicitly **not** part of ingestion — it happens later, on-demand, driven by the scoring function.

## 8. Notification Engine

Scheduler worker (APScheduler, MVP) runs periodically per user: checks quiet hours/caps → runs scoring function → JIT-generates if not cached → enqueues to `notifications_queue`. MVP delivery is **polling** (Wear OS `WorkManager` job hitting `/api/v1/notifications/next` every 15–30 min) — avoids needing an FCM/push project for MVP; push is a clearly-flagged V1 addition once background polling proves unreliable on-watch (Samsung's battery optimization).

## 9. Learning Algorithm

`fsrs` (py-fsrs, FSRS-5/6) applied per (user, concept), not per card. Response mapping: `didnt_know→Again`, `knew_it` fast/slow→`Good`/`Hard`, free-text (V1) graded by LLM rubric → Again/Hard/Good/Easy. A secondary "depth of understanding" signal tracks whether a concept is only ever answered correctly on shallow content types (Recall) while failing deeper ones (Why/Application) — fed back into the scorer to target weak content types, actively resisting rote drift.

## 10. Wear OS UX

Pure renderer of server payloads, Kotlin + Jetpack Compose for Wear (`androidx.wear.compose`): Home/complication (due-count, server-computed) → Content card (renders whatever `content_type` payload arrives, size-bounded server-side for the 30–60s budget) → Response (4 buttons; V2 adds voice via `RemoteInput`, still just POSTing text) → Settings (frequency/quiet hours). No scheduling/scoring/generation logic on-device, by architecture.

## 11. Risks

JIT-generation latency (mitigate: pre-generate next 1–3 candidates during idle time) · hallucinated content (mitigate: grounding tags) · cold start (needs onboarding messaging) · scoring-function tuning risk (config-tunable weights, expect iteration) · Wear OS dev friction as its own time-boxed, decoupled workstream · provider API drift (adapter-contract tests in CI) · privacy/copyright of uploaded docs sent to LLM APIs (payoff of provider-agnostic design: point at a local model if needed) · scope creep back to the doc's full 30×26 ambition (must be enforced in code review).

## 12. MVP Scope (explicit cuts)

- 30×26 exhaustive generation → **JIT generation of ~8 dimensions × 6 content types** (definition, intuition, formula, real-world application, common misconception, analogy, connection, why-it-matters / Recall, Deep Question, Why Question, Connection, Analogy, Common Mistake). Full lists arrive V1/V2.
- Continuous autonomous traversal → explicit scoring function on a periodic schedule.
- Multi-user auth → single default local user (schema supports more later).
- Web dashboard → Swagger docs + one minimal upload page.
- Voice/conversation/offline/research mode → V2/V3, per the doc's own placement.
- FCM push → polling.
- Postgres/Redis/real S3 → **SQLite + MinIO (S3-compatible, local Docker) + inline task execution**; swap is config-only, not new code.
- Dedicated graph DB → none; relational adjacency suffices at MVP scale.

**MVP core loop:** upload → parse → extract concepts → dedup → graph edges → FSRS init → scorer picks next concept → JIT-generate grounded content → notification queued → Wear OS polls & displays → user responds → FSRS updates → repeat.

## 13. V1 / V2 / V3

**V1**: multi-user auth (JWT), Postgres migration, Redis cache + RQ/Celery activated, real S3, FCM push, expand toward full 26/30 library, basic React dashboard (upload, history, simple graph view), weekly digest, voice/free-text grading.

**V2**: full graph visualization/exploration, matured explain-it-back grading, proactive misconception surfacing, interview/challenge modes, offline mode (pre-rendered next-N cached on watch, still zero on-device logic), research/paper mode, learning analytics, revisit dedicated graph DB if needed.

**V3**: cross-user/shared knowledge bases with per-user FSRS layered on top, collaborative features, multi-modal generation (auto-diagrams), LMS/institutional plugins, autonomous "curriculum agent" that detects prerequisite gaps and sources remedial material.

## 14. MVP Scaffold — What Gets Built Right After Approval

```
anki/
  README.md
  Claude_Master_Prompt_AI_Learning_Companion.md
  docs/design-doc.md                 # this plan, saved into the repo
  backend/
    pyproject.toml
    alembic.ini / alembic/versions/
    app/
      main.py                        # FastAPI app factory
      config.py                      # pydantic-settings; all adapter-selection env vars
      dependencies.py                # DI: get_db, get_llm_client, get_storage, get_queue
      api/v1/{documents,concepts,content,reviews,notifications,users,router}.py
      core/llm/{base,anthropic_client,openai_client,local_client,factory}.py
      core/embeddings/{base,sentence_transformers_client,factory}.py
      core/storage/{base,s3_client,factory}.py
      core/queue/{base,inline_queue,rq_queue,factory}.py
      core/cache/{base,memory_cache,redis_cache,factory}.py
      db/base.py
      db/models/{user,document,concept,content_item,review,notification}.py
      pipeline/ingest.py
      pipeline/parsing/{text_pdf_parser,ocr_tesseract_parser,llm_vision_parser,factory}.py
      pipeline/extraction/{concept_extractor,dedup,graph_builder}.py
      pipeline/generation/content_generator.py
      pipeline/generation/prompts/
      scheduling/{fsrs_engine,scorer,scheduler_worker}.py
      schemas/
      tests/
    Dockerfile
  wearos/README.md                   # populated once Android Studio scaffold exists
  docker-compose.yml
  .env.example
  Makefile
```

**Docker Compose (MVP):** `api` (uvicorn), `worker` (same image, runs scheduler + pipeline as a separate process), `minio` (S3-compatible storage + seed-bucket init). SQLite is a mounted file, no DB container yet. Redis/RQ documented but not run by default — proving the swap is config-only without adding MVP complexity.

**Steps to execute immediately after approval:**
1. `git init`, `.gitignore` (Python + Android + env files), README.
2. `backend/pyproject.toml`: FastAPI, SQLAlchemy, Alembic, pydantic-settings, `anthropic`, `openai`, `boto3`, `sentence-transformers`, `fsrs`, `APScheduler`, `pytest`, `httpx`.
3. `config.py` with every adapter-selection env var.
4. DB models + first Alembic migration (full MVP schema).
5. Base `Protocol`s + one concrete implementation each (Anthropic, sentence-transformers, MinIO/boto3, inline queue) + factories.
6. Minimal FastAPI app: health check + `/api/v1/documents` upload wired to storage only (no pipeline yet) — proves the skeleton runs end-to-end.
7. `docker-compose.yml` + `.env.example` + `Makefile` (`up`/`migrate`/`seed`/`test`).
8. Smoke test: `docker compose up`, upload a test PDF via curl/Swagger, confirm it lands in MinIO and a `documents` row appears with `status=uploaded`.
9. Real pipeline/scoring feature work begins only after that skeleton is verified — out of scope for this scaffold step.
10. Wear OS environment setup (§15) proceeds in parallel as a decoupled workstream.

## 15. Wear OS Dev Environment (one-time prerequisite)

1. Install Android Studio (current stable), verify bundled JDK 17+.
2. SDK Manager: Wear OS system images (API 33/34), platform-tools, emulator.
3. New project from "Wear OS — Empty Compose Activity" template.
4. Boot a Wear OS emulator, confirm template app runs.
5. Pair physical Samsung Galaxy Watch: enable Developer Options + ADB debugging (Wi-Fi), `adb connect <watch-ip>:5555`, confirm via `adb devices`, run template app on it.
6. Wire networking to the local FastAPI dev server (LAN IP); Retrofit/OkHttp + `WorkManager` for battery-conscious polling.
7. Scaffold thin-client structure: `presentation/` (Home, ContentCard, Response screens), `data/` (Retrofit/ktor client hitting `/api/v1/notifications/next`, `/api/v1/reviews`), `di/` — deliberately no domain/business-logic layer, enforcing the thin-client constraint architecturally.
8. Testing workflow: Compose UI tests, manual smoke test against local backend (`10.0.2.2` from emulator; LAN IP/`adb reverse` for physical watch), documented deploy-to-physical-watch runbook.
9. Do not build real watch screens/features until the backend MVP core loop (§12) is functional — this step only needs a running, connectable thin-client shell.

---

## Verification

- **Backend skeleton**: `docker compose up`, hit `/health`, upload a sample PDF via curl/Swagger, confirm a `documents` row is created with `status=uploaded` and the file lands in MinIO; run `pytest` for the adapter-contract tests.
- **Cloud-readiness check**: flip `.env` to a Postgres profile (add a temporary Postgres service) and confirm the same code/migrations work unchanged — proves the config-not-rewrite claim before building further.
- **Wear OS shell**: run in the Wear OS emulator, confirm it can reach the local backend and render a hardcoded/test payload from `/api/v1/notifications/next`; confirm a button tap POSTs an interaction back; repeat on the physical Samsung Galaxy Watch via ADB.

### Critical files
- `backend/app/core/llm/base.py` — LLMClient Protocol (provider-agnostic constraint)
- `backend/app/config.py` — twelve-factor adapter selection
- `backend/app/scheduling/scorer.py` — the "what's most valuable right now" function
- `docker-compose.yml` — MVP local stack
- `backend/app/db/models/` — schema
