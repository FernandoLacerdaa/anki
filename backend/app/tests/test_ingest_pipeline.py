import io

import fitz
import pytest

from app.core.llm.base import GenerationRequest
from app.db.models import DocumentChunk


class FakeLLMClient:
    """Controllable structured-output fake — distinguishes extraction vs. teacher calls by
    the schema's top-level property names, so each pipeline stage gets a realistic canned
    response without needing a real API key or network access."""

    def __init__(self) -> None:
        self.extraction_calls = 0
        self.teacher_calls = 0
        self.opportunity_calls = 0
        self.expansion_calls = 0
        self.metadata_calls = 0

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
                            # A typed mathematical node, carrying its notation verbatim — the
                            # thing the pre-OPUS pipeline could not represent at all.
                            "node_type": "algorithm",
                            "latex": r"\theta_{t+1} = \theta_t - \eta \nabla J(\theta_t)",
                        },
                        {
                            "title": "Chain Rule",
                            "summary": "A rule for differentiating compositions of functions.",
                            "confidence": 0.9,
                            "node_type": "theorem",
                            "latex": r"(f \circ g)'(x) = f'(g(x)) g'(x)",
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
                        "node_type": "algorithm",
                        "latex": r"\theta_{t+1} = \theta_t - \eta \nabla J(\theta_t)",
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

        # The adaptive Teacher Agent (multi-block) — used by the opportunities stage.
        if properties == {"headline", "blocks", "grounding"}:
            self.opportunity_calls += 1
            return {
                "headline": "The update rule is just the chain rule with a step size",
                "blocks": [
                    {"block_type": "intuition", "content": "Follow the steepest downhill direction.", "latex": None},
                    {
                        "block_type": "formula",
                        "content": "The update itself.",
                        "latex": r"\theta_{t+1} = \theta_t - \eta \nabla J(\theta_t)",
                    },
                ],
                "grounding": "inferred",
            }

        # Study Space metadata (IMPROVEMENTS.md) — one call at ingestion. No difficulty: the study
        # space's difficulty label was removed (it was a guess nothing consumed). The difficulty on
        # *expansions* below is a different, real teaching signal and stays.
        if properties == {"title", "description", "subject", "estimated_duration_minutes", "dominant_topics"}:
            self.metadata_calls += 1
            return {
                "title": "Gradient Descent Foundations",
                "description": "How gradient descent optimizes via the chain rule.",
                "subject": "Machine Learning",
                "estimated_duration_minutes": 45,
                "dominant_topics": ["optimization", "calculus"],
            }

        # The Knowledge Expansion Engine — used by the expansion stage of ingestion.
        if properties == {"expansions"}:
            self.expansion_calls += 1
            return {
                "expansions": [
                    {
                        "expansion_type": "assumption",
                        "title": "Gradient descent assumes a well-scaled loss surface",
                        "insight": "A single global step size implicitly assumes every direction has comparable curvature; when they don't, it zig-zags.",
                        "teaching_angle": "Ask what happens on an elongated valley.",
                        "educational_value": 0.85,
                        "difficulty": "intermediate",
                        "already_in_notes": False,
                    },
                    {
                        "expansion_type": "geometric_intuition",
                        "title": "Each step is a projection onto the steepest-descent direction",
                        "insight": "The negative gradient is the direction of steepest local decrease; the step is a move along it scaled by eta.",
                        "teaching_angle": "Draw the level sets and the perpendicular gradient.",
                        "educational_value": 0.8,
                        "difficulty": "intermediate",
                        "already_in_notes": False,
                    },
                ]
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
    # The opportunities stage (OPUS Task 3) runs the *adaptive* Teacher Agent, which resolves its
    # client from a different module. Missing this is not a cosmetic gap: without it the stage
    # falls through to whatever provider .env names and issues real, billed API calls from the
    # test suite. conftest's `never_call_a_real_provider` is the backstop that makes that
    # impossible; this patch is what gives the stage a *controllable* response.
    monkeypatch.setattr("app.pipeline.generation.adaptive_teacher.get_llm_client", lambda: fake_client)
    # The Knowledge Expansion Engine runs as the final ingest stage and resolves its client from
    # its own module — same guard rationale as the opportunities stage above.
    monkeypatch.setattr("app.pipeline.knowledge_expansion.engine.get_llm_client", lambda: fake_client)
    monkeypatch.setattr("app.pipeline.study_space.metadata.get_llm_client", lambda: fake_client)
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

    # One extraction call per chunk — the invariant that matters. The chunk count itself depends
    # on CHUNK_TARGET_WORDS, so asserting a literal here would break every time that is tuned.
    db = client.SessionLocal()
    chunk_count = db.query(DocumentChunk).filter(DocumentChunk.document_id == document["id"]).count()
    db.close()
    assert chunk_count >= 1
    assert fake_llm_client.extraction_calls == chunk_count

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


def test_typed_mathematical_nodes_survive_ingestion(client, fake_llm_client):
    """OPUS Task 1: a formula is extracted AS a formula, carrying its notation verbatim.

    Before this, both of these would have been stored as untyped prose "concepts" and the LaTeX
    would have been discarded — so nothing downstream could tell an algorithm from a theorem, or
    know what either of them actually says.
    """
    pdf_bytes = _make_two_page_pdf()
    document_id = client.post(
        "/api/v1/documents", files={"file": ("lecture.pdf", pdf_bytes, "application/pdf")}
    ).json()["id"]

    db = client.SessionLocal()
    try:
        from app.db.models import DocumentChunk, Concept

        concepts = {c.name: c for c in db.query(Concept).all()}

        assert concepts["Gradient Descent"].node_type == "algorithm"
        assert concepts["Chain Rule"].node_type == "theorem"
        assert concepts["Gradient Descent"].latex == r"\theta_{t+1} = \theta_t - \eta \nabla J(\theta_t)"
        assert concepts["Chain Rule"].latex == r"(f \circ g)'(x) = f'(g(x)) g'(x)"
    finally:
        db.close()


def test_document_yields_many_diverse_opportunities(client, fake_llm_client):
    """OPUS Task 3: a document becomes a COLLECTION of teaching opportunities, not one insight."""
    pdf_bytes = _make_two_page_pdf()
    document_id = client.post(
        "/api/v1/documents", files={"file": ("lecture.pdf", pdf_bytes, "application/pdf")}
    ).json()["id"]

    response = client.get(f"/api/v1/documents/{document_id}/opportunities")
    assert response.status_code == 200
    opportunities = response.json()

    # The default is 5 per document (config: opportunities_per_document).
    assert len(opportunities) > 1, "a document still produced only a single teaching opportunity"

    strategies = [o["strategy"] for o in opportunities]
    assert all(strategies), "an opportunity was stored without recording how it teaches"
    assert len(set(strategies)) == len(strategies), f"the same strategy was used twice: {strategies}"

    # Task 5: diversity of the *kind* of thinking, not merely of the strategy's name.
    families = {o["family"] for o in opportunities}
    assert len(families) > 1, f"every opportunity used the same way of thinking: {families}"

    # None have been shown to the student yet — this is the pool Skip draws from.
    assert all(o["served"] is False for o in opportunities)


def test_opportunity_failure_does_not_discard_the_knowledge_graph(client, fake_llm_client, monkeypatch):
    """The opportunities stage is the most expensive one and the last one. If it fails, the
    concepts, edges and insight already built are still valid and must survive — a document must
    not be marked `error` (and its graph thrown away) because an enrichment step fell over."""

    async def boom(*args, **kwargs):
        raise RuntimeError("LLM provider is down")

    monkeypatch.setattr("app.pipeline.ingest.generate_document_opportunities", boom)

    pdf_bytes = _make_two_page_pdf()
    document_id = client.post(
        "/api/v1/documents", files={"file": ("lecture.pdf", pdf_bytes, "application/pdf")}
    ).json()["id"]

    document = client.get(f"/api/v1/documents/{document_id}").json()
    assert document["status"] == "processed", "a failed enrichment stage failed the whole ingest"

    assert len(client.get(f"/api/v1/documents/{document_id}/concepts").json()) == 2
    assert client.get(f"/api/v1/documents/{document_id}/opportunities").json() == []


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


class SlowFakeLLMClient(FakeLLMClient):
    """FakeLLMClient with a fixed per-call delay, and a record of how many calls overlapped.

    Wall-clock alone would be a flaky assertion on a loaded machine, so the peak-concurrency
    counter is the real signal: it is >1 only if calls genuinely ran at the same time.
    """

    DELAY_SECONDS = 0.05

    def __init__(self) -> None:
        super().__init__()
        self.in_flight = 0
        self.peak_in_flight = 0

    async def generate_structured(self, request: GenerationRequest, json_schema: dict) -> dict:
        import asyncio

        self.in_flight += 1
        self.peak_in_flight = max(self.peak_in_flight, self.in_flight)
        try:
            await asyncio.sleep(self.DELAY_SECONDS)
            return await super().generate_structured(request, json_schema)
        finally:
            self.in_flight -= 1


@pytest.fixture()
def slow_fake_llm_client(monkeypatch):
    fake_client = SlowFakeLLMClient()
    for target in (
        "app.pipeline.extraction.concept_extractor.get_llm_client",
        "app.pipeline.generation.teacher_agent.get_llm_client",
        "app.pipeline.generation.adaptive_teacher.get_llm_client",
        "app.pipeline.knowledge_expansion.engine.get_llm_client",
        "app.pipeline.study_space.metadata.get_llm_client",
    ):
        monkeypatch.setattr(target, lambda: fake_client)
    return fake_client


def test_ingestion_runs_independent_llm_calls_concurrently(client, slow_fake_llm_client):
    """Ingestion issues many independent calls (per chunk, per opportunity, per concept).

    Running them one at a time made an upload cost the SUM of every latency, which is what made
    processing a document take tens of seconds. This asserts they overlap.
    """
    pdf_bytes = _make_two_page_pdf()

    client.post("/api/v1/documents", files={"file": ("slow.pdf", pdf_bytes, "application/pdf")})

    assert slow_fake_llm_client.peak_in_flight > 1, (
        "no two LLM calls ever overlapped — the pipeline is still fully sequential"
    )


def test_ingestion_respects_the_configured_concurrency_ceiling(client, slow_fake_llm_client, monkeypatch):
    """Unbounded fan-out only hurts under real load: a provider rate limit, or one student's
    upload starving everyone else's. The ceiling is what makes this safe to scale."""
    from app.config import get_settings

    monkeypatch.setenv("LLM_MAX_CONCURRENCY", "2")
    get_settings.cache_clear()

    pdf_bytes = _make_two_page_pdf()
    client.post("/api/v1/documents", files={"file": ("bounded.pdf", pdf_bytes, "application/pdf")})

    assert slow_fake_llm_client.peak_in_flight <= 2, (
        f"peaked at {slow_fake_llm_client.peak_in_flight} concurrent calls, ceiling was 2"
    )
    get_settings.cache_clear()


def test_chunk_concepts_are_embedded_in_one_call_before_any_write(client, fake_llm_client, monkeypatch):
    """The "database is locked" regression.

    ConceptResolver.resolve embedded ONE candidate per call. Resolving a chunk therefore issued a
    synchronous provider round-trip per concept — and after the first flush, SQLite's single write
    lock is already held, so every later round-trip happened inside an open write transaction. A
    real document held the lock ~60s (past the 15s busy timeout) and a concurrent upload's INSERT
    failed with OperationalError: database is locked.

    Two things are asserted: the batch is embedded in one call, and no embedding call happens
    after the first DB write for that chunk.
    """
    from app.pipeline.extraction.dedup import ConceptResolver

    events = []

    class RecordingEmbeddingClient(FakeEmbeddingClient):
        def embed(self, texts):
            events.append(("embed", len(texts)))
            return super().embed(texts)

    monkeypatch.setattr("app.pipeline.ingest.get_embedding_client", lambda: RecordingEmbeddingClient())

    original_flush = ConceptResolver._resolve_with_embedding

    def recording_resolve(self, candidate, embedding, document_id):
        events.append(("write", candidate.title))
        return original_flush(self, candidate, embedding, document_id)

    monkeypatch.setattr(ConceptResolver, "_resolve_with_embedding", recording_resolve)

    client.post("/api/v1/documents", files={"file": ("lock.pdf", _make_two_page_pdf(), "application/pdf")})

    embed_events = [e for e in events if e[0] == "embed"]
    assert embed_events, "no embedding calls recorded — the fixture did not take effect"
    # A chunk with N concepts must cost ONE call carrying N texts, not N calls of one text each.
    assert any(count > 1 for _name, count in embed_events), (
        f"every embedding call carried a single text ({embed_events}) — still one round-trip per concept"
    )

    # No embedding call may follow the first write: that is the pattern that held the lock.
    first_write = next((i for i, e in enumerate(events) if e[0] == "write"), None)
    assert first_write is not None
    after_first_write = [e for e in events[first_write:] if e[0] == "embed"]
    assert not after_first_write, (
        f"{len(after_first_write)} embedding call(s) ran after the first write — network I/O is "
        "back inside the open write transaction"
    )
