from anthropic import AsyncAnthropic

from app.core.llm.base import GenerationRequest, GenerationResult


class AnthropicLLMClient:
    def __init__(self, api_key: str | None, default_model: str) -> None:
        self._client = AsyncAnthropic(api_key=api_key)
        self._default_model = default_model

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        response = await self._client.messages.create(
            model=request.model or self._default_model,
            max_tokens=request.max_tokens,
            system=request.system or "",
            messages=request.messages,
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        return GenerationResult(
            text=text,
            raw_model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            stop_reason=response.stop_reason or "unknown",
        )

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        """Forces structured output via a single tool call whose input_schema is json_schema."""
        tool_name = "emit_result"
        response = await self._client.messages.create(
            model=request.model or self._default_model,
            max_tokens=request.max_tokens,
            system=request.system or "",
            messages=request.messages,
            tools=[{"name": tool_name, "description": "Emit the structured result.", "input_schema": json_schema}],
            tool_choice={"type": "tool", "name": tool_name},
        )
        for block in response.content:
            if block.type == "tool_use" and block.name == tool_name:
                return block.input
        raise ValueError("Anthropic response did not include the expected tool_use block")
