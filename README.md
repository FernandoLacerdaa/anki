<div align="center">

<img src="docs/images/logo.svg" width="88" alt="Palmful logo">

# Palmful

**An adaptive learning system that turns your study material into short lessons on a Wear OS watch.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![LLM](https://img.shields.io/badge/LLM-Anthropic%20%7C%20OpenAI%20%7C%20local-8B7CF6) ![Kotlin](https://img.shields.io/badge/Kotlin-Jetpack%20Compose-7F52FF?logo=kotlin&logoColor=white) ![Wear OS](https://img.shields.io/badge/Wear%20OS-4285F4?logo=wearos&logoColor=white) ![Tests](https://img.shields.io/badge/tests-376%20passing-5FD08A)

[The idea](#the-idea) · [Features](#what-it-does) · [Architecture](#architecture) · [Engineering](#engineering-decisions) · [Stack](#tech-stack) · [Run it](#running-it)

</div>

<br>

<p align="center"><img src="docs/images/hero.png" width="100%" alt="Palmful lessons and streak on a Wear OS watch"></p>

## The idea

I spend a lot of my day outside home: commuting, waiting in lines, walking between places. That time adds
up to hours every week, and I wasn't using any of it to study. Reading a PDF on a phone is clumsy, and
flashcard apps never worked for me with technical subjects. Memorising that "a hash map is O(1)" is not the
same as understanding *why*.

What I wanted was a teacher that fits in a few seconds of attention. So I built one for myself.

I upload what I'm studying (lecture notes, a chapter, a paper) and Palmful turns it into a map of the
concepts inside it. During the day my watch shows me one idea at a time, explained from a different angle
each time: an intuition, an analogy, the formula, the assumption that usually gets skipped. I answer with a
tap. If I got it, it moves on. If I didn't, it comes back later, explained another way.

The goal is building a real mental model of a subject, not memorising cards.

## What it does

<p align="center"><img src="docs/images/lesson.png" width="100%" alt="A lesson on the watch, card by card"></p>

**Upload once, get a curriculum.** Every upload becomes a *study space*. The backend reads the document
(including scanned pages through OCR), extracts the concepts and how they relate (prerequisite of, part of,
example of), and keeps the 40 most central ones. Each space gets a title, a subject, a difficulty level and
a learning order. Equations and multi-line derivations survive parsing intact, which matters a lot for
maths-heavy material.

**Lessons that explain instead of quiz.** A lesson is a few short cards built for that concept and for my
current level. There are 18 teaching strategies: intuition first, analogy, geometric interpretation,
derivation, proof sketch, worked example, historical motivation, probabilistic or optimisation
perspective, engineering application, common misconception and more. The same concept comes back from a
different angle next time.

**Goes beyond the notes.** A knowledge expansion step asks what an expert would teach around a concept that
the material leaves out: the hidden assumption, where the result breaks, a surprising consequence, the
geometric picture. It stays inside the subject I'm studying and never mixes in unrelated uploads.

**Adapts to every answer.** *Knew it*, *didn't know*, *another way* or *teach me more* each update a
per-concept model of what I know. That model decides what comes next: a new concept, a review just before I
would forget something, or a harder angle on something I already understand.

<p align="center"><img src="docs/images/habit.png" width="100%" alt="Streak, daily goal, levels and watch pairing"></p>

**Keeps the habit going.** A daily goal, streak, levels and badges live on the watch. By design they never
influence what gets taught: a long streak says nothing about understanding.

**A phone app to go with it.** Upload a PDF from any app through the share sheet, browse the library,
follow progress per subject, and manage the account. The watch never asks you to type: it shows a short
code that you confirm on the phone.

## Architecture

<p align="center"><img src="docs/images/architecture.svg" width="100%" alt="Ingestion and serving architecture"></p>

All the intelligence lives in a Python backend. The watch and phone apps are thin Kotlin clients over a
REST API, so the behaviour can change without shipping a new app.

The system is split into two paths with very different requirements:

- **Ingestion** runs once per upload on a background worker and is allowed to be slow and expensive. It
  parses, cleans and chunks the document, uses an LLM to extract concepts and relations, deduplicates them
  with embeddings into a graph, trims it to the most central concepts, writes the space's metadata, and
  generates a pool of lessons ahead of time. Every stage is timed and logged.
- **Serving** runs every time the watch asks for something and has to be fast and predictable. It never
  calls an LLM. It reads the student model, ranks the candidates and returns a lesson that already exists.

## Engineering decisions

### 1. The LLM writes, it never decides

The most important rule in the codebase: choosing *what* to teach is plain, deterministic code, and the LLM
is only used to *write* the lesson.

The orchestrator enumerates every eligible `(concept, lesson type)` pair in the current study space and
scores each one on 11 named factors:

| Factor | Pushes towards |
|---|---|
| Expected learning gain | concepts where a lesson would move the needle most |
| Retention benefit | concepts I'm about to forget (from FSRS retrievability) |
| Novelty, curiosity | fresh material and topics I showed interest in |
| Transfer and connection potential | central concepts that unlock others |
| Mastery gap, concept maturity | what I know least, or have only seen one way |
| Knowledge state priority | foundations before advanced topics |
| Time since last interaction | spacing |
| Cognitive load *(subtracted)* | easing off after a run of mistakes |

Every weight is visible in one config object, ties break on a fixed key, and the same state always produces
the same decision. Each decision carries its own explanation, serialised straight from the score breakdown
rather than generated afterwards (trimmed example):

```json
{
  "concept": "Gauss-Markov theorem",
  "content_type": "recall",
  "total_score": 4.31,
  "top_factors": [
    { "label": "forgetting probability is high", "contribution": 0.82 },
    { "label": "foundational priority is high",  "contribution": 0.71 },
    { "label": "cognitive load is acceptable",   "contribution": -0.12 }
  ]
}
```

This makes the teaching logic testable with ordinary unit tests and debuggable by reading a number, which
an LLM-in-the-loop policy would not allow.

### 2. A real student model, not a right/wrong counter

Each concept carries FSRS spaced-repetition state (stability, difficulty, retrievability) plus a discrete
knowledge state: `unknown → seen → recognized → recallable → understood → connected → mastered → teachable`,
with `forgotten` and `recovered` for decay. The state machine is a pure function. One subtle detail: it
looks at retrievability from *before* the current answer, otherwise a correct answer would hide the fact
that the concept had been decaying. Mastery, transfer ability and curiosity are tracked as separate
signals, and engagement-only taps like *interesting* are stored without being graded.

### 3. The watch never waits for AI

Generating a lesson takes about 3 seconds, which is too slow for a glance at a watch. So lessons are
generated in the background into a per-space pool. Serving ranks candidates in SQL and returns the
highest-ranked concept that already has a lesson ready, in roughly 35 to 70 ms. When the pool runs low it
refills itself in the background; live generation is only a fallback for an empty pool. Generation commits
one item at a time, so a slow LLM call never holds a database write lock.

### 4. Study spaces are hard boundaries

Each upload is an isolated graph. The same term in two subjects stays two separate concepts, and every
function on the learning path takes the space id as a required argument, so a forgotten parameter can never
silently produce a cross-subject decision. A dedicated test suite asserts the boundary holds. This also
makes deletion clean: a space is marked deleted instantly, then purged in a single transaction in the
background, so a crash leaves it retryable rather than half removed.

### 5. Maths survives the pipeline

Most PDF pipelines flatten a display equation into a run-on line before any model sees it, and a naive
de-hyphenation rule will merge a subtraction that wraps at the margin (`x -` then `y`) into the symbol `xy`. Here, notation is detected
deterministically (LaTeX, Unicode maths from PDF text layers, OCR output), masked before any cleaning regex
runs, and chunking treats a contiguous maths block as atomic. The knowledge graph is typed too: formulas,
theorems, definitions, derivations and algorithms are distinct node kinds.

### 6. Tests that can't spend money

376 backend tests run in under 20 seconds. A guard applied to every test forces a mock LLM at the settings
layer and plants unusable API keys, so a new call site added later can never make real, billed requests
during a test run. Watch screens are rendered headlessly with Robolectric (the watch images above come from
those tests), so layouts can be checked without a device.

### 7. Provider-agnostic and ready for more than one user

The LLM (Anthropic, OpenAI or any OpenAI-compatible local model), embeddings, OCR, storage, queue, cache and
database are each chosen by an environment variable behind a small adapter: SQLite and inline jobs on a
laptop, Postgres, Redis/RQ and S3 in the cloud, same code. Accounts use per-device revocable sessions,
password reset by emailed code, ownership checks on every id in a URL, and per-user limits on uploads and
lessons that are charged before any expensive work starts.

## Tech stack

| Layer | Tools |
|---|---|
| **Backend** | Python 3.11, FastAPI, Pydantic, SQLAlchemy 2, Alembic, structlog |
| **AI** | Anthropic and OpenAI APIs (or a local model), sentence-transformers embeddings, FSRS |
| **Documents** | PyMuPDF, pypdf, Tesseract OCR or LLM vision |
| **Data and jobs** | SQLite (WAL) / PostgreSQL, Redis + RQ, APScheduler, S3 / MinIO |
| **Watch and phone** | Kotlin, Jetpack Compose and Compose for Wear OS, Hilt, Retrofit, Moshi |
| **Quality** | pytest, Robolectric render tests, Docker Compose |

## Repository

```
backend/
  app/pipeline/        ingestion, knowledge graph, student model, orchestrator, lesson generation
  app/engagement/      streak, goals, levels, badges (kept out of the teaching logic on purpose)
  app/accounts/        sign-in, sessions, watch pairing, ownership, limits
  app/api/             REST API
wearos/                watch app
android/               phone app
docs/                  design notes and README images
```

## Running it

```bash
cp .env.example .env     # add an API key, or set LLM_PROVIDER=mock to run fully offline
make up                  # API, worker and MinIO, served on http://localhost:8000
make migrate
make test
```

The apps build with Android Studio's bundled JDK and SDK:

```bash
cd android && ./gradlew :app:assembleDebug -PankiBaseUrl=http://<your-lan-ip>:8000/
cd wearos  && ./gradlew :app:assembleDebug -PankiBaseUrl=http://<your-lan-ip>:8000/
```

## Status

I use Palmful for my own studies. The backend is the most mature part. The phone and watch apps are being
prepared for a first public release.

<br>

<p align="center"><sub>Built by Fernando Dantas</sub></p>
