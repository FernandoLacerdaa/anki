import asyncio

from app.core.llm.base import GenerationRequest
from app.core.llm.mock_client import MockLLMClient


def test_generate_returns_placeholder_text():
    client = MockLLMClient()
    result = asyncio.run(client.generate(GenerationRequest(messages=[{"role": "user", "content": "hi"}])))
    assert result.text
    assert result.stop_reason == "end_turn"


def test_generate_structured_honors_required_and_min_items():
    schema = {
        "type": "object",
        "properties": {
            "concepts": {
                "type": "array",
                "minItems": 2,
                "items": {
                    "type": "object",
                    "properties": {"title": {"type": "string"}, "confidence": {"type": "number"}},
                    "required": ["title", "confidence"],
                },
            },
            "note": {"type": "string"},
        },
        "required": ["concepts"],  # "note" is optional and should be omitted
    }
    client = MockLLMClient()
    request = GenerationRequest(messages=[{"role": "user", "content": "x"}])
    result = asyncio.run(client.generate_structured(request, schema))

    assert "note" not in result
    assert len(result["concepts"]) == 2
    for concept in result["concepts"]:
        assert isinstance(concept["title"], str)
        assert isinstance(concept["confidence"], float)


def test_generate_structured_uses_first_enum_value():
    schema = {
        "type": "object",
        "properties": {"grounding": {"type": "string", "enum": ["grounded", "inferred"]}},
        "required": ["grounding"],
    }
    client = MockLLMClient()
    request = GenerationRequest(messages=[{"role": "user", "content": "x"}])
    result = asyncio.run(client.generate_structured(request, schema))
    assert result["grounding"] == "grounded"
