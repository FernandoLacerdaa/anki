# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An AI learning companion: uploaded documents become a per-document knowledge graph, and a
deterministic orchestrator decides what to teach next, delivered as short interactions on a Wear OS
watch. The goal is mental-model construction, not flashcard recall (despite the repo name, this is
unrelated to the Anki flashcard app).

`backend/` owns all intelligence. `wearos/` and `android/` are thin REST clients.

`wearos/` **compiles and packages, but has never been run.** The toolchain does exist here, contrary
to what this file and `wearos/README.md` long claimed — Android Studio's bundled JDK 21 plus the
installed SDK are enough:

```bash
cd wearos
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
export ANDROID_HOME="$HOME/Library/Android/sdk"
./gradlew :app:assembleDebug          # verified: BUILD SUCCESSFUL, produces a debug APK
```

`android/` builds the same way (its Gradle wrapper was missing and has been added):

```bash
cd android
./gradlew :app:assembleDebug                                 # same JAVA_HOME / ANDROID_HOME
./gradlew :app:assembleDebug -PankiBaseUrl=http://<lan-ip>:8000/
```

Use them — a client change that hasn't been compiled isn't finished, and the first real compile of
`android/` found a bug that had been sitting in the source since it was written. There is no AVD, and
the phone and watch are only sometimes attached over adb — don't claim runtime behaviour works on a
device you didn't run it on.

**The watch UI can be seen without a watch.** The render tests (Robolectric, native graphics) draw
screens on a 216dp round screen, scroll them, and write the frames to
`wearos/app/build/screenshots/*.png`: `LessonRenderTest` (the lesson) and `StreakRenderTest` (the
streak page in five states, with the pager's dots). Use them for any watch layout change and look at
the images; shared plumbing is in `src/test/.../presentation/RenderHarness.kt`:

```bash
cd wearos && ./gradlew :app:testDebugUnitTest --tests '*RenderTest*' \
    -PlessonFixtures=/dir/of/notification/json   # optional: real lessons, kept out of the repo
```

## Commands

```bash
make up          # docker compose up --build (api + worker + minio); API on :8000
make down
make migrate     # alembic upgrade head inside the api container
make seed        # python -m app.db.seed
make test        # cd backend && .venv/bin/pytest
make logs
```

Backend dev without Docker (venv already exists at `backend/.venv`):

```bash
cd backend
.venv/bin/pytest                                          # full suite, ~266 tests, ~13s
.venv/bin/pytest app/tests/test_orchestrator.py           # one file
.venv/bin/pytest app/tests/test_orchestrator.py::test_x   # one test
.venv/bin/alembic revision --autogenerate -m "message"    # new migration
.venv/bin/uvicorn app.main:app --reload
```

No linter or formatter is configured — don't invent one. Async tests call `asyncio.run()` directly
rather than using `pytest-asyncio` markers; follow that pattern.

## Architecture

### The core separation: decide vs. generate

This is the invariant most likely to be violated by a careless change.

- **Learning Orchestrator** (`app/pipeline/orchestrator/`) decides *what* to teach.
  **100% deterministic — no LLM call, ever.** `candidates.py` enumerates eligible
  `(concept, content_type)` pairs; `scoring.py` combines 11 named components into one score;
  `explanation.py` is pure serialization of that breakdown, never a new inference.
- **Teacher Agent** (`app/pipeline/generation/`) is the only place that generates teaching content.

Two rules inside scoring: **no hidden weights** (every factor appears in `ScoringWeights` and
surfaces in `ScoreBreakdown.components`/`.contributions`), and **stable ordering** (ties break on
`(concept_id, content_type)` so identical inputs always rank identically).

### Study Space is THE learning boundary

A "Study Space" is a `Document` row (kept to avoid churning every API and test). Its `id` is passed
around as `study_space_id`, and `Concept.document_id` is the scope key everything else inherits —
reviews, expansions and content items all scope through their concept.

**The scope is mandatory, not optional.** `generate_candidates`, `rank_candidates`, `select_next`,
`run_knowledge_expansion`, `serve_next_notification` and `generate_notification` all take
`study_space_id` as a required positional argument. It used to default to `None`, meaning "every
concept this user owns", so any caller that forgot it silently got a cross-subject decision. If you
find yourself adding `study_space_id: str | None = None` to a learning-path function, that is the
bug. `app/tests/test_study_space_isolation.py` asserts the boundary holds; keep it passing.

Scoping also covers the API and the background jobs: every teaching endpoint requires a space
(`POST /notifications/generate`, `POST /expansions/run`, `GET /expansions/pending`), the learning
path lives at `GET /study-spaces/{id}/learning-path` and `…/next-decision`, and the scheduler
iterates spaces one at a time rather than running account-wide.

Its `id` scopes:

- Concept dedup never merges across spaces (`ConceptResolver(study_space_id=...)`) — the same term
  in two spaces stays two nodes. This is what makes deletion safe: a concept belongs to exactly one
  space, so purging one can't orphan another. Only the `User` row is shared.
- `select_next(study_space_id=...)` confines the decision to the chosen space.
- Space metadata (title, subject, difficulty, concept count) is generated once at ingestion and
  stored permanently (`pipeline/study_space/metadata.py`) — never recomputed per request.

### Precompute-first serving (the latency mandate)

**The watch path must make no synchronous LLM call.** `pipeline/notification/engine.py`
(`serve_next_notification`) ranks candidates in pure SQL, then serves the highest-ranked concept
that already has an unserved pre-generated opportunity in the pool — ~35-70ms, `served_from:
precomputed_pool`. Live generation (~3s) is a fallback for a genuinely empty pool only.

The pool is filled at ingestion (`opportunities_per_document`) and reactively topped up in the
background when it drops below `opportunity_pool_min`. Two consequences worth remembering: generation
**commits per item** (holding SQLite's write lock across a multi-second LLM call caused
`database is locked`), and SQLite runs in WAL mode with a busy timeout.

### Ingestion pipeline

`pipeline/ingest.py` runs on a worker thread with its own DB session:
fetch+parse → clean → chunk → extract concepts → dedup/merge via embeddings → insert into graph →
**concept budget** → study-space metadata → first insight → opportunity pool → knowledge expansion.
Each stage is wrapped in `timed_stage` for structured timing logs.

The **concept budget** (`pipeline/concept_budget.py`, `MAX_CONCEPTS_PER_SPACE`, default 40) keeps a
space's most central concepts and deletes the rest. It must stay *right after* insertion: at that
point only edges reference the new concepts, so deleting is clean; anywhere later, reviews, lessons
and expansions would reference them. It deletes rather than flags because the orchestrator's candidate
generation does not filter on `Concept.status`.

There is no concept graph view. Progress is per Study Space — `GET /study-spaces/{id}/progress`
returns three bucket counts that always sum to the concept count, plus capped lists (up next, needs
review, recently learned). Both the phone's Progress tab and `/dashboard` render that. The old
`/dashboard/graph` and `/dashboard/summary` endpoints drew every concept across every subject and
are deleted; don't bring an account-wide graph back.

### Student model

`pipeline/student_model/`: FSRS state (stability/difficulty/retrievability) + composite signals +
a discrete `knowledge_state` machine. `derive_knowledge_state()` is a pure function with a subtle
contract — the caller must apply the FSRS update and recompute composites *before* calling it, but
must pass `pre_review_retrievability` from the **old** card, or decay detection is masked by the
answer that just succeeded.

`response_type` is one of `knew_it | didnt_know | interesting | explain_more`. Only the first two are
graded; engagement-only signals create a `ReviewState` that stays `unknown` — a past bug where such
concepts then matched no candidate branch and disappeared from rotation forever.

### There is no cross-document knowledge graph (NEW_STRUCTURE)

Connection discovery is **deleted** — the package, the `/connections/*` API, the
`connection_opportunities` table and its tests are gone, and migration `e5a8c3d7b201` drops the
table. Do not reintroduce cross-document concept matching, similarity-based connection discovery,
or any global connection queue. Two concepts in different Study Spaces are two unrelated subjects.

`pipeline/knowledge_expansion/` is what deepens learning instead: it takes ONE concept from the
current space and asks the LLM for surrounding expertise. Going beyond the source material is
still wanted; reaching into another upload is not.

### Config and adapters

Twelve-factor: every infra/provider choice is an env var in `app/config.py`, resolved through a
factory in `app/core/<thing>/factory.py`. Swapping providers is never a code change.
`LLM_PROVIDER` (anthropic/openai/local/mock), `EMBEDDING_PROVIDER`, `OCR_BACKEND`, `STORAGE_BACKEND`,
`QUEUE_BACKEND` (inline/rq), `CACHE_BACKEND`, `DATABASE_URL` (SQLite local, Postgres cloud).

Factories resolve the provider from settings **on every call**, not at import time — the test guard
depends on this.

### Tests never reach a real provider

`app/tests/conftest.py` has an autouse fixture that forces `LLM_PROVIDER=mock`, plants unusable API
keys, and clears the `lru_cache` on `get_settings`/`get_llm_client`/`get_embedding_client`. This
replaced a per-test patching convention that failed silently in the expensive direction: a new call
site left old tests green while issuing real billed calls. Keep the guard at the settings layer;
per-test client overrides are a ceiling on top of it, not a replacement.

The `client` fixture also monkeypatches `SessionLocal`/`get_storage_client` inside `pipeline.ingest`
and `pipeline.study_space.deletion`, because those run outside a FastAPI request and
`app.dependency_overrides` doesn't reach them. Any new module that opens its own session on a worker
thread needs the same treatment.

## Other things to know

- **The game layer lives in `app/engagement/`** (streak, repair, daily goal, flame tier, XP/levels,
  achievements) — outside `app/pipeline/`, and a test forbids pipeline modules from importing it: a
  long streak is not evidence of understanding, so it must never influence what gets taught. The
  streak and levels are pure functions of `ReviewLog`; only `users.daily_goal` and the `achievements`
  table (earned + celebrated-yet) are stored. A "lesson" is a distinct content item per local day, so
  repeated taps can't farm XP. The flame tier is decided server-side so all three clients agree.

- **Accounts live in `app/accounts/`** — outside `app/pipeline/` (a test forbids the pipeline importing
  it): sign-in decides whose data a request may touch, never what is taught. Email + password (stdlib
  scrypt), one revocable `auth_sessions` row per device holding a SHA-256 of a random token. Every
  `/api/v1` route except sign-up, sign-in and the watch's pairing calls requires a session — declared
  on the router as a backstop, and swept by `test_every_api_route_…`. The watch never types: it shows
  a code (`watch_pairings`) that the signed-in phone confirms, then polls for its own token. A
  forgotten password is reset with a six-digit emailed code (`password_resets`, hashed, 15 minutes,
  five guesses); `EMAIL_BACKEND=console` (default) writes the email to the server log instead of
  sending it, `smtp` sends it (`SMTP_*` settings, `app/core/email/`).
- **Email codes** (`app/accounts/email_verification.py`): confirming the account's address and moving
  to a new one share one table; the email only changes when the new inbox returns the code. The
  public pages (`app/web/pages.py`: /support, /privacy, /terms, /delete-account) are what the Play
  listing links to; `POST /auth/delete-account` is deliberately public (email + password).
- **Client JSON uses generated Moshi adapters** — every DTO needs `@JsonClass(generateAdapter = true)`;
  there is no reflection fallback, so a missing annotation fails at runtime, not compile time.
  Release builds are R8-shrunk and need `ankiReleaseBaseUrl=https://…` (README "Releasing").
- **The product is called Palmful** (the repo and Kotlin packages still say anki). Both apps ship as
  `applicationId = "com.palmful.app"` — permanent once on Play; don't change it again.
- **Every id in a URL goes through `app/accounts/ownership.py`** (`owned_space`, `owned_concept`,
  `owned_notification`, `owned_expansion`), which answers 404 for another user's row. A new route that
  takes an id and skips this is a data leak between users.
- **Per-user limits** (`app/accounts/limits.py`): uploads per rolling 30 days, lessons per rolling day,
  max upload size — all settings, 0 = unlimited. `charge()` runs before the expensive work and 429s
  with a sentence the clients show as-is. Background jobs only run for users seen in the last
  `BACKGROUND_ACTIVE_DAYS`. In-memory sign-in throttles (`throttle.py`) assume one API process.
- **Tests:** `client` signs every request in as `default@local` (what the older tests seed);
  `auth_client` uses real tokens. Code that runs on a worker thread with its own `SessionLocal` must be
  monkeypatched in `_make_client`, as `app.accounts.deletion` is.
- **Deletion is split**: `DELETE /study-spaces/{id}` marks + stamps `deleted_at` and returns 202
  instantly; a background task purges everything in one transaction that rolls back on failure, so a
  crash leaves the space marked-deleted-and-retryable, never half-gone.
- **Docs**: `docs/` holds the three canonical design docs (design-doc, knowledge-engine-design,
  intelligence-layer-design). The old root task briefs (`OPUS.md`, `FEATURES.MD`, `IMPROVEMENTS.MD`,
  `NEW_STRUCTURE.MD`, `STEP2..STEP4*`, …) that code comments cite by name were removed from the tree;
  read them from git history (`git log --all -- <name>`) when a comment's intent is unclear.
- **README.md is the public project page** (for people discovering the repo); keep it short.
- **`docs/CHANGELOG.md` is the changelog of record**, organized by the brief that produced each pass, and each
  section ends with an explicit "known limitations" list. This project's standard is to state gaps
  rather than hide them — when you leave something unverified, say so there in the same style.
