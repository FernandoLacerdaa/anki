<p align="center"><img src="docs/images/logo.svg" width="96" alt="Palmful logo"></p>

<h1 align="center">Palmful</h1>

<p align="center">Turns the material I'm studying into short lessons on my Wear OS watch,<br>and decides what to teach next based on what I actually know.</p>

<p align="center">
  <img src="docs/images/w-title.png" width="200" alt="A lesson title on the watch">
  <img src="docs/images/w-analogy.png" width="200" alt="An analogy card">
  <img src="docs/images/w-formula.png" width="200" alt="A formula card">
  <img src="docs/images/w-streak.png" width="200" alt="The daily streak page">
</p>

## Why I built it

I spend a lot of time outside home: commuting, waiting, walking between places. That time adds up, but I
never used it to study. Reading a PDF on a phone is clumsy, and flashcard apps never worked for me with
technical subjects. Memorising that "a hash map is O(1)" is not the same as understanding why.

So I built this for myself. I upload what I'm studying, and during the day my watch shows me one idea at a
time, explained from different angles: an intuition, an analogy, the formula, the assumption that usually
gets skipped. If I get it, it moves on. If I don't, it comes back later, explained another way. The goal is
building a mental model, not memorising cards.

## What it does

- **Upload once, get a curriculum.** Each PDF becomes a *study space* with a generated title, subject,
  difficulty and its most important concepts, ordered by prerequisites. Equations and derivations survive
  parsing intact.
- **Lessons that explain.** Each lesson is a few short cards picked for that concept and for my level, out
  of more than a dozen teaching strategies (intuition, analogy, worked example, geometric reading,
  derivation, misconception, engineering application...). It also adds what a good teacher would mention but
  the notes left out, like hidden assumptions and failure cases.
- **Adapts to my answers.** "Knew it", "didn't know", "another way" or "teach me more" all update a per-concept
  model of what I know, and that model decides what comes next: a new concept, a review before I forget, or
  a harder angle.
- **Keeps the habit.** Daily goal, streak, levels and badges on the watch. By design they never influence
  what gets taught.
- **Phone app** for uploading (including sharing a PDF from any app), the library and progress. The watch
  signs in by showing a code that I confirm on the phone.

<p align="center"><img src="docs/images/w-actions.png" width="200" alt="Lesson actions on the watch">
&nbsp;&nbsp;<img src="docs/images/progress.png" width="200" alt="Progress for a study space"></p>

## How it works

All the intelligence lives in a Python backend. The watch and phone apps are thin Kotlin clients over a
REST API.

```mermaid
flowchart LR
    A[PDF] --> B[Parse + OCR<br>math-aware cleaning<br>and chunking]
    B --> C[LLM concept and<br>relation extraction]
    C --> D[Embedding dedup<br>knowledge graph<br>per study space]
    D --> E[Lesson pool<br>generated ahead]
    F[Student model<br>FSRS + knowledge state] --> G[Orchestrator<br>deterministic scoring]
    D --> G
    G --> H[Watch]
    E --> H
    H -- answer --> F
```

### Engineering decisions I care about

**Deciding is separate from generating.** Choosing *what* to teach is plain code with no LLM call. The
orchestrator enumerates eligible (concept, lesson type) candidates and scores them on 11 named factors
(expected learning gain, retention benefit, novelty, transfer potential, cognitive load, current mastery,
time since last seen, and others). Every weight is visible, ties break in a fixed order, and each decision
carries a breakdown of why it won. The same state always gives the same decision, which makes it testable
and explainable. The LLM is used only to write the lesson.

**A real student model.** Each concept holds FSRS spaced-repetition state (stability, difficulty,
retrievability) plus a discrete knowledge state that moves from `unknown` through `recallable` and
`understood` to `mastered`, and decays back when retrievability drops. Mastery, transfer and curiosity are
tracked as separate signals.

**No waiting on the watch.** Lessons are generated in the background into a pool. Serving ranks
candidates in SQL and returns a pre-generated lesson in tens of milliseconds; live generation (about 3 s)
is only a fallback when the pool is empty, and the pool refills itself when it runs low.

**Grounded expansion, no cross-subject noise.** Each study space is an isolated graph: the same term in two
subjects stays two concepts, and every learning-path function requires the space id (a test enforces the
boundary). To go deeper, a knowledge-expansion step asks the LLM what an expert would teach around *one*
concept that the notes don't cover, instead of matching concepts across unrelated uploads.

**Provider-agnostic.** LLM (Anthropic, OpenAI or a local model), embeddings, OCR, storage, queue, cache and
database are each picked by an environment variable behind a small adapter. SQLite + inline jobs locally,
Postgres + Redis/RQ + S3 in the cloud, same code.

**Tests that can't spend money.** About 370 backend tests run in under 20 seconds. A test-wide guard forces a mock LLM
at the settings layer, so a new call site can never make real, billed API calls during a test run. Watch
screens are rendered headlessly with Robolectric so layouts can be checked without a device.

**Multi-user from the start.** Email/password accounts with per-device revocable sessions, password reset
by emailed code, ownership checks on every id in a URL, per-user limits on uploads and lessons, and a
deletion flow that runs in one transaction so a study space is never left half removed.

### Stack

**Backend:** Python 3.11, FastAPI, SQLAlchemy 2 + Alembic, SQLite / PostgreSQL, Anthropic and OpenAI APIs,
sentence-transformers, FSRS, APScheduler, Redis + RQ, S3 / MinIO, PyMuPDF, Tesseract, structlog, Docker,
pytest.

**Clients:** Kotlin, Jetpack Compose (Wear OS and Android), Hilt, Retrofit + Moshi, Robolectric.

## Repository

```
backend/    FastAPI service: ingestion, knowledge graph, student model, orchestrator, lesson generation, API
wearos/     Wear OS app (Kotlin, Compose for Wear)
android/    Phone app: upload, library, progress, account, watch pairing
docs/       Design docs and the development log
```

## Running it

```bash
cp .env.example .env        # set LLM_PROVIDER and an API key, or LLM_PROVIDER=mock to run offline
make up                     # API, worker and MinIO on http://localhost:8000
make migrate
make test                   # backend test suite
```

The apps build with Android Studio's JDK and SDK:

```bash
cd android && ./gradlew :app:assembleDebug -PankiBaseUrl=http://<your-lan-ip>:8000/
cd wearos  && ./gradlew :app:assembleDebug -PankiBaseUrl=http://<your-lan-ip>:8000/
```

## Status

I use it for my own studies. The backend is the most mature part; the phone and watch apps are getting
close to a first public release. Design notes are in [`docs/`](docs/), and
[`docs/CHANGELOG.md`](docs/CHANGELOG.md) records how the project evolved, including what is still
unverified at each step.
