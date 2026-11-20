from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Twelve-factor config: every infra/adapter choice is an env var, never a code change."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["local", "staging", "production"] = "local"
    log_level: str = "INFO"

    # Database — SQLite locally, Postgres in the cloud, same models/migrations either way.
    database_url: str = "sqlite:///./data/anki.db"

    # LLM — provider-agnostic; swap without touching business logic.
    llm_provider: Literal["anthropic", "openai", "local", "mock"] = "anthropic"
    llm_model: str = "claude-sonnet-5"

    # A cheaper/faster model for the pipeline's *mechanical* stages — concept extraction and
    # Study Space metadata. Both are constrained structured-output tasks scored against a JSON
    # schema, not open-ended teaching, so they don't need the reasoning the teaching model is
    # chosen for. Left unset, everything uses `llm_model` exactly as before; the name is
    # provider-specific (e.g. "gpt-4o-mini", "claude-haiku-4-5-20251001"), so there is no safe
    # default to pick here. Teaching content is deliberately NOT routed through this.
    llm_fast_model: str | None = None

    # How many words the chunker aims to put in one chunk, and therefore the size of the unit
    # the extractor is asked about. This is the single biggest lever on what ingesting a document
    # costs, because extraction issues ONE LLM call per chunk: a 500-page book produced 126 chunks
    # at 750 words and spent 5m44s — 94% of its total ingestion time — on that stage alone.
    # Doubling it roughly halves the calls, the cost and the wall time.
    #
    # The ceiling is not the model's context (a few thousand words is nothing to it) but its
    # OUTPUT budget: one call must still be able to return every concept in the chunk inside
    # `max_tokens`. Raising this far beyond ~2000 risks a chunk whose concepts don't fit in the
    # response, which silently loses the tail of it.
    chunk_target_words: int = 1500

    # The most concepts one Study Space keeps after extraction (0 = unlimited). Extraction is
    # exhaustive — a 500-page book yielded 304 concepts, which is an index, not a curriculum, and
    # drew an unreadable dashboard. The most central concepts are kept (see
    # pipeline/concept_budget.py); a typical lecture has far fewer than this and is untouched.
    max_concepts_per_space: int = 40

    # Ceiling on LLM calls in flight at once within a single pipeline stage. Ingestion issues
    # many independent calls (one per chunk, per opportunity, per concept expanded); running them
    # sequentially made a document take tens of seconds for no reason. This bounds the resulting
    # fan-out so one upload can't exhaust a provider rate limit or starve concurrent users —
    # the number that matters once more than one person uploads at a time.
    llm_max_concurrency: int = 5
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    local_llm_base_url: str = "http://localhost:11434/v1"

    # Embeddings — "sentence_transformers" (default) runs a small model locally, no API cost,
    # but needs the "local-embeddings" extra installed (pulls in PyTorch). "openai" calls the
    # embeddings API instead — no local ML compute at all, small per-call cost.
    embedding_provider: Literal["sentence_transformers", "openai"] = "sentence_transformers"
    embedding_model: str = "all-MiniLM-L6-v2"  # e.g. "text-embedding-3-small" for the openai provider

    # Document parsing / OCR.
    ocr_backend: Literal["tesseract", "llm_vision"] = "tesseract"

    # Object storage — MinIO locally, real S3/R2 in the cloud via the same boto3 client.
    storage_backend: Literal["s3"] = "s3"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "anki-documents"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "us-east-1"

    # Task queue — inline (in-process) for MVP, Redis-backed RQ once it's needed.
    queue_backend: Literal["inline", "rq"] = "inline"
    redis_url: str = "redis://localhost:6379/0"

    # Cache — in-memory for MVP, Redis later.
    cache_backend: Literal["memory", "redis"] = "memory"

    # Notification scheduling.
    scheduler_interval_minutes: int = 20

    # How many distinct teaching opportunities to pre-generate per ingested document (OPUS Task 3),
    # and the level the pool is topped back up to when it runs low. Each one is a separate LLM call,
    # so this is the main token-cost knob in the pipeline: it trades generation cost for a pool the
    # orchestrator and Skip can serve from instantly. 0 disables pre-generation entirely (every
    # lesson is then generated live, which costs the student ~3s of waiting).
    opportunities_per_document: int = 5

    # Reactive refill threshold: when a study space's unserved pool drops below this, serving a
    # lesson also schedules a background top-up. Without it the pool only ever filled at ingestion,
    # drained under normal use, and every lesson after that fell back to a live ~3s LLM call —
    # exactly the "the app is generating something…" wait the design exists to prevent.
    # Must stay < opportunities_per_document, or a refill could trigger on a full pool.
    opportunity_pool_min: int = 3

    # Accounts (app/accounts/). A signed-in device stays signed in while it is used at least once
    # in this many days; an unused one (a lost phone) signs itself out.
    session_idle_days: int = 60
    # How long a watch's pairing code stays valid once shown.
    pairing_code_minutes: int = 10

    # Per-user limits (app/accounts/limits.py) — every user spends the same provider key, so these
    # are what stop one account from spending everyone's budget. 0 = unlimited.
    uploads_per_month: int = 10  # rolling 30 days; deleting a space doesn't give the upload back
    lessons_per_day: int = 200  # rolling 24 hours; every lesson served, skipped to or expanded
    max_upload_mb: int = 25

    # Email — only used for password-reset codes. "console" writes the email to the server log
    # (local development); "smtp" sends it through any SMTP provider.
    email_backend: Literal["console", "smtp"] = "console"
    email_from: str = "no-reply@localhost"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None

    # What students see in emails and on the public pages (/support, /privacy, /terms,
    # /delete-account). One place to change when the app is renamed before launch.
    app_name: str = "Palmful"
    # Where "Contact support" goes, from the apps and the web pages.
    support_email: str = "support@localhost"
    # Who runs the service, as named in the privacy policy and terms (a person or a company).
    operator_name: str = "The developer"
    # The public address of this server, used for links inside emails.
    public_url: str = "http://localhost:8000"

    # Background jobs (expansion, pool warming, notifications) only run for users seen within this
    # many days, so an abandoned account stops costing LLM calls.
    background_active_days: int = 14


@lru_cache
def get_settings() -> Settings:
    return Settings()
