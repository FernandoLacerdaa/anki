from app.core.llm.openai_client import OpenAILLMClient


class LocalLLMClient(OpenAILLMClient):
    """A locally-hosted model behind an OpenAI-compatible API (e.g. Ollama, vLLM). Same wire
    protocol as OpenAILLMClient — only the base_url differs, so we just reuse it."""

    def __init__(self, base_url: str, default_model: str) -> None:
        super().__init__(api_key="not-needed", default_model=default_model, base_url=base_url)
