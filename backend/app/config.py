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

    # How many distinct teaching opportunities to pre-generate per ingested document (OPUS Task 3).
    # Each one is a separate LLM call at ingestion time, so this is the main token-cost knob in the
    # pipeline: it trades ingestion cost for a richer pool for the orchestrator and for Skip to
    # draw on. 0 disables pre-generation entirely (Skip then generates on demand instead).
    opportunities_per_document: int = 5


@lru_cache
def get_settings() -> Settings:
    return Settings()
