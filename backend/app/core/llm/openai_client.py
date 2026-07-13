import json

from openai import AsyncOpenAI

from app.core.llm.base import GenerationRequest, GenerationResult


class OpenAILLMClient:
    def __init__(self, api_key: str | None, default_model: str, base_url: str | None = None) -> None:
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self._default_model = default_model

    def _messages(self, request: GenerationRequest) -> list[dict]:
        messages = list(request.messages)
        if request.system:
            messages = [{"role": "system", "content": request.system}, *messages]
        return messages

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        response = await self._client.chat.completions.create(
            model=request.model or self._default_model,
            max_tokens=request.max_tokens,
            messages=self._messages(request),
        )
        choice = response.choices[0]
        return GenerationResult(
            text=choice.message.content or "",
            raw_model=response.model,
            input_tokens=response.usage.prompt_tokens if response.usage else 0,
            output_tokens=response.usage.completion_tokens if response.usage else 0,
            stop_reason=choice.finish_reason or "unknown",
        )

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        response = await self._client.chat.completions.create(
            model=request.model or self._default_model,
            max_tokens=request.max_tokens,
            messages=self._messages(request),
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "emit_result", "schema": json_schema, "strict": True},
            },
        )
        return json.loads(response.choices[0].message.content or "{}")
