import random
import uuid

from app.core.llm.base import GenerationRequest, GenerationResult


class MockLLMClient:
    """Deterministic, network-free provider — same LLMClient interface as Anthropic/OpenAI.
    Fills any json_schema with placeholder values (honoring type/required/minItems/enum), so it
    works for arbitrary structured-output calls without being hand-tailored to one prompt. Useful
    for local development without API keys and as the LLM_PROVIDER=mock config option."""

    def __init__(self, default_model: str = "mock-model") -> None:
        self._default_model = default_model

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        text = "This is a mock response. Configure LLM_PROVIDER=anthropic|openai|local for real output."
        return GenerationResult(
            text=text,
            raw_model=request.model or self._default_model,
            input_tokens=0,
            output_tokens=len(text.split()),
            stop_reason="end_turn",
        )

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        return _fill_schema(json_schema)


def _fill_schema(schema: dict):
    schema_type = schema.get("type", "object")

    if "enum" in schema:
        return schema["enum"][0]

    if schema_type == "object":
        properties = schema.get("properties", {})
        required = schema.get("required", list(properties.keys()))
        return {name: _fill_schema(subschema) for name, subschema in properties.items() if name in required}

    if schema_type == "array":
        min_items = schema.get("minItems", 0)
        item_schema = schema.get("items", {"type": "string"})
        return [_fill_schema(item_schema) for _ in range(min_items)]

    if schema_type == "string":
        return f"mock-{uuid.uuid4().hex[:8]}"

    if schema_type in ("number", "integer"):
        return round(random.uniform(0.5, 0.9), 2) if schema_type == "number" else 1

    if schema_type == "boolean":
        return True

    return None
