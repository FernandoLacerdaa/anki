import io

import fitz
import pytest

from app.core.llm.base import GenerationRequest


class FakeLLMClient:
    """Controllable structured-output fake — distinguishes extraction vs. teacher calls by
    the schema's top-level property names, so each pipeline stage gets a realistic canned
    response without needing a real API key or network access."""

    def __init__(self) -> None:
        self.extraction_calls = 0
        self.teacher_calls = 0

    async def generate(self, request: GenerationRequest):
        raise NotImplementedError("not used by this pipeline slice")

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        properties = set(json_schema.get("properties", {}).keys())

        if properties == {"concepts", "edges"}:
            self.extraction_calls += 1
            if self.extraction_calls == 1:
                return {
                    "concepts": [
                        {
                            "title": "Gradient Descent",
                            "summary": "An iterative optimization algorithm that follows the negative gradient.",
                            "confidence": 0.95,
                        },
                        {
                            "title": "Chain Rule",
                            "summary": "A rule for differentiating compositions of functions.",
                            "confidence": 0.9,
                        },
                    ],
                    "edges": [
                        {
                            "from_title": "Gradient Descent",
                            "to_title": "Chain Rule",
                            "relation_type": "prerequisite",
                            "confidence": 0.85,
                        }
                    ],
                }
            # second chunk re-mentions Gradient Descent under a slightly different name —
            # exercises the cross-chunk dedup/merge path.
            return {
                "concepts": [
                    {
                        "title": "Gradient Descent",
                        "summary": "An iterative optimization algorithm that follows the negative gradient.",
                        "confidence": 0.92,
                    }
                ],
                "edges": [],
            }

        if properties == {"title", "body", "grounding"}:
            self.teacher_calls += 1
            return {
                "title": "Why gradients point the way they do",
                "body": "Gradient descent is really just the chain rule applied repeatedly to find a direction of steepest change.",
                "grounding": "inferred",
            }

        raise AssertionError(f"Unexpected structured-output schema: {properties}")


class FakeEmbeddingClient:
    """Deterministic, orthogonal-enough vectors so real dedup logic (cosine similarity) is
    exercised without needing to download/run sentence-transformers in tests."""

    _VECTORS = {
        "Gradient Descent": [1.0, 0.0, 0.0],
        "Chain Rule": [0.0, 1.0, 0.0],
    }

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            match = next((vector for title, vector in self._VECTORS.items() if text.startswith(title)), None)
            vectors.append(match or [0.0, 0.0, 1.0])
        return vectors


def _make_two_page_pdf() -> bytes:
    doc = fitz.open()
    page1 = doc.new_page()
    # insert_text() doesn't wrap a single long string — write many short lines instead so
    # PyMuPDF actually records >750 words in the content stream (get_text() doesn't care that
    # most lines fall outside the visible page bounds, only that they were written at all).
    # This forces the chunker to flush after page 1, guaranteeing 2 chunks -> 2 extraction calls.
    for i in range(60):
        page1.insert_text((72, 72 + i * 10), ("filler " * 14).strip())
    page2 = doc.new_page()
    page2.insert_text((72, 72), "A closing paragraph mentioning gradient descent again.")
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture()
def fake_llm_client(monkeypatch):
    fake_client = FakeLLMClient()
    monkeypatch.setattr("app.pipeline.extraction.concept_extractor.get_llm_client", lambda: fake_client)
    monkeypatch.setattr("app.pipeline.generation.teacher_agent.get_llm_client", lambda: fake_client)
    return fake_client


@pytest.fixture(autouse=True)
def fake_embedding_client(monkeypatch):
    fake_client = FakeEmbeddingClient()
    monkeypatch.setattr("app.pipeline.ingest.get_embedding_client", lambda: fake_client)
    return fake_client


def test_full_vertical_slice(client, fake_llm_client):
    pdf_bytes = _make_two_page_pdf()

    upload_response = client.post(
        "/api/v1/documents",
        files={"file": ("lecture.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_response.status_code == 201
    document_id = upload_response.json()["id"]

    # SynchronousTaskQueue already ran the pipeline to completion by the time upload returns.
    document = client.get(f"/api/v1/documents/{document_id}").json()
    assert document["status"] == "processed"

    assert fake_llm_client.extraction_calls == 2  # one per chunk

    concepts_response = client.get(f"/api/v1/documents/{document_id}/concepts")
    assert concepts_response.status_code == 200
    concepts = concepts_response.json()

    # "Gradient Descent" was extracted from both chunks and must have been merged, not duplicated.
    gradient_descent_concepts = [c for c in concepts if c["name"] == "Gradient Descent"]
    assert len(gradient_descent_concepts) == 1
    assert len(concepts) == 2  # Gradient Descent (merged) + Chain Rule

    gradient_descent = gradient_descent_concepts[0]
    chain_rule = next(c for c in concepts if c["name"] == "Chain Rule")

    # the prerequisite edge should show up from both endpoints, in the correct direction
    assert any(
        r["concept_name"] == "Chain Rule" and r["relation_type"] == "prerequisite" and r["direction"] == "outgoing"
        for r in gradient_descent["related"]
    )
    assert any(
        r["concept_name"] == "Gradient Descent" and r["relation_type"] == "prerequisite" and r["direction"] == "incoming"
        for r in chain_rule["related"]
    )

    insights_response = client.get(f"/api/v1/documents/{document_id}/insights")
    assert insights_response.status_code == 200
    insights = insights_response.json()

    assert len(insights) == 1  # exactly one insight per document, per Step3's scope
    insight = insights[0]
    assert insight["title"]
    assert insight["body"]
    assert insight["grounding"] == "inferred"
    # the Teacher Agent should have picked the higher-degree concept (Gradient Descent has 1
    # edge, Chain Rule has 1 edge too - tie broken by creation order, Gradient Descent first)
    assert insight["concept_name"] == "Gradient Descent"
    assert fake_llm_client.teacher_calls == 1


def test_empty_document_produces_no_insight(client, fake_llm_client):
    doc = fitz.open()
    doc.new_page()  # a page with no text at all
    pdf_bytes = doc.tobytes()
    doc.close()

    upload_response = client.post(
        "/api/v1/documents",
        files={"file": ("blank.pdf", pdf_bytes, "application/pdf")},
    )
    document_id = upload_response.json()["id"]

    concepts = client.get(f"/api/v1/documents/{document_id}/concepts").json()
    insights = client.get(f"/api/v1/documents/{document_id}/insights").json()

    assert concepts == []
    assert insights == []
    assert fake_llm_client.extraction_calls == 0
