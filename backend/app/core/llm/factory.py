from functools import lru_cache

from app.config import get_settings
from app.core.llm.base import LLMClient


@lru_cache
def get_llm_client() -> LLMClient:
    settings = get_settings()

    if settings.llm_provider == "anthropic":
        from app.core.llm.anthropic_client import AnthropicLLMClient

        return AnthropicLLMClient(api_key=settings.anthropic_api_key, default_model=settings.llm_model)

    if settings.llm_provider == "openai":
        from app.core.llm.openai_client import OpenAILLMClient

        return OpenAILLMClient(api_key=settings.openai_api_key, default_model=settings.llm_model)

    if settings.llm_provider == "local":
        from app.core.llm.local_client import LocalLLMClient

        return LocalLLMClient(base_url=settings.local_llm_base_url, default_model=settings.llm_model)

    if settings.llm_provider == "mock":
        from app.core.llm.mock_client import MockLLMClient

        return MockLLMClient(default_model=settings.llm_model)

    raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
