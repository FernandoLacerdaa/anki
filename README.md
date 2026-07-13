# Anki — AI Learning Companion

An AI learning companion that turns uploaded documents into a knowledge graph and teaches through short, high-density interactions on a Samsung Galaxy Watch (Wear OS). Optimizes for mental-model construction, not flashcard recall.

See [`Claude_Master_Prompt_AI_Learning_Companion.md`](./Claude_Master_Prompt_AI_Learning_Companion.md) for the original product vision, and [`docs/design-doc.md`](./docs/design-doc.md) for the architecture, critique, MVP scope, and roadmap.

## Project layout

- `backend/` — FastAPI service: ingestion pipeline, knowledge graph, scheduling/scoring, REST API. Owns all intelligence; the watch is a thin client.
- `wearos/` — Kotlin/Jetpack Compose for Wear OS app. Pure presentation layer over the backend REST API.
- `docker-compose.yml` — local MVP stack (API, worker, MinIO).

## Quickstart (backend, MVP)

```bash
cp .env.example .env
docker compose up --build
curl http://localhost:8000/health
```

## Status

MVP scaffold in progress — see `docs/design-doc.md` §12 for current scope and §14 for the scaffold checklist.
