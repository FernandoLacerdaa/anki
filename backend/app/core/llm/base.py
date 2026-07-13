from typing import Protocol

from pydantic import BaseModel


class GenerationRequest(BaseModel):
    system: str | None = None
    messages: list[dict]  # [{"role": "user"|"assistant", "content": str}]
    max_tokens: int = 1024
    model: str | None = None  # override the configured default
    effort: str | None = None  # adapters that don't support it ignore it


class GenerationResult(BaseModel):
    text: str
    raw_model: str
    input_tokens: int
    output_tokens: int
    stop_reason: str


class LLMClient(Protocol):
    """Provider-agnostic interface. Swapping Anthropic/OpenAI/local is an adapter + config
    change (LLM_PROVIDER/LLM_MODEL) — business logic only ever depends on this Protocol."""

    async def generate(self, request: GenerationRequest) -> GenerationResult: ...

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict: ...
