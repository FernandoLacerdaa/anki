from functools import lru_cache

from app.config import get_settings
from app.core.embeddings.base import EmbeddingClient


@lru_cache
def get_embedding_client() -> EmbeddingClient:
    settings = get_settings()

    if settings.embedding_provider == "sentence_transformers":
        from app.core.embeddings.sentence_transformers_client import SentenceTransformersEmbeddingClient

        return SentenceTransformersEmbeddingClient(model_name=settings.embedding_model)

    if settings.embedding_provider == "openai":
        from app.core.embeddings.openai_client import OpenAIEmbeddingClient

        return OpenAIEmbeddingClient(api_key=settings.openai_api_key, model_name=settings.embedding_model)

    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider}")
