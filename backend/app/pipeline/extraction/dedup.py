import structlog
from sqlalchemy.orm import Session

from app.core.embeddings.base import EmbeddingClient
from app.db.models import Concept
from app.pipeline.extraction.embedding_codec import decode_embedding, encode_embedding
from app.pipeline.extraction.schemas import CandidateConcept
from app.pipeline.similarity import cosine_similarity

logger = structlog.get_logger()

SIMILARITY_THRESHOLD = 0.87  # per docs/design-doc.md §7 — above this, merge deterministically


class ConceptResolver:
    """Deterministic entity resolution (no LLM adjudication, per Step3's explicit instruction).
    Merges a candidate into an existing concept when embedding similarity clears the threshold —
    checked against both the user's pre-existing graph and concepts already resolved earlier in
    this same ingestion run, so cross-chunk duplicates within one document merge too."""

    def __init__(
        self, db: Session, user_id: str, embedding_client: EmbeddingClient, study_space_id: str | None = None
    ) -> None:
        """`study_space_id` scopes the merge pool to one Study Space (IMPROVEMENTS.md). Concepts
        no longer merge across spaces: a "Gradient Descent" in the ML space and one in the
        Optimization space are deliberately kept as separate nodes, because each Study Space is
        its own coherent context and its graph must stay scoped to it. Cross-chunk dedup *within*
        a space still works (the whole space shares one pool). When omitted, falls back to the
        old user-wide pool — only for callers that predate spaces."""
        self.db = db
        self.user_id = user_id
        self.embedding_client = embedding_client
        query = db.query(Concept).filter(Concept.user_id == user_id, Concept.status == "active", Concept.embedding.isnot(None))
        if study_space_id is not None:
            query = query.filter(Concept.document_id == study_space_id)
        self._pool: list[tuple[Concept, list[float]]] = [
            (concept, decode_embedding(concept.embedding)) for concept in query.all()
        ]

    @staticmethod
    def _embedding_text(candidate: CandidateConcept) -> str:
        return f"{candidate.node_type} {candidate.title}: {candidate.summary}"

    def embed_candidates(self, candidates: list[CandidateConcept]) -> list[list[float]]:
        """Embed candidates with no DB access at all, so the caller can get every network call
        out of the way before opening a write transaction. Ingestion embeds the whole document's
        candidates in one call this way — see resolve_many."""
        if not candidates:
            return []
        return self.embedding_client.embed([self._embedding_text(c) for c in candidates])

    def resolve_many(
        self,
        candidates: list[CandidateConcept],
        document_id: str,
        embeddings: list[list[float]] | None = None,
    ) -> list[tuple[Concept, bool]]:
        """Resolve a whole chunk's candidates, embedding them in ONE call, before any DB write.

        This ordering is the fix for a production "database is locked" failure, and it is the
        reason this method exists at all. `resolve` embeds a single candidate, so resolving a
        chunk meant one synchronous HTTP round-trip per concept — and after the first `flush`
        below, SQLite's single write lock is already held. Every later round-trip was therefore
        network I/O performed *inside* an open write transaction, holding the lock for as long as
        the embedding provider took: measured at ~60s for one document, far past the 15s busy
        timeout, so a concurrent upload's INSERT died with "database is locked".

        Embedding the batch up front means the write transaction opens only once every network
        call has already returned. It also collapses N provider round-trips into one.

        Order is preserved and resolution stays strictly sequential: each candidate is matched
        against a pool that already contains the ones before it, so cross-chunk merge behaviour
        is identical to resolving them one at a time.

        `embeddings` lets the caller supply vectors computed earlier. Ingestion uses it to embed
        every chunk's candidates in a single call up front: otherwise chunk 2's embedding call
        would land after chunk 1's writes, which is the same lock-holding pattern one level up.
        """
        if not candidates:
            return []

        if embeddings is None:
            embeddings = self.embed_candidates(candidates)
        return [
            self._resolve_with_embedding(candidate, embedding, document_id)
            for candidate, embedding in zip(candidates, embeddings)
        ]

    def resolve(self, candidate: CandidateConcept, document_id: str) -> tuple[Concept, bool]:
        """Single-candidate resolution. Prefer `resolve_many` for a batch — see its docstring for
        why embedding one at a time holds SQLite's write lock across network calls."""
        embedding = self.embedding_client.embed([self._embedding_text(candidate)])[0]
        return self._resolve_with_embedding(candidate, embedding, document_id)

    def _resolve_with_embedding(
        self, candidate: CandidateConcept, embedding: list[float], document_id: str
    ) -> tuple[Concept, bool]:
        """Returns (concept, was_merged). Pure CPU + DB; performs no network I/O, deliberately.

        Merging is gated on matching `node_type`, not similarity alone. "Bayes' Rule" (formula)
        and "Proof of Bayes' Rule" (proof) sit far above the similarity threshold — they are
        *about* the same mathematics — but they are different educational objects: one is a
        statement to recall, the other an argument to follow. Collapsing them would erase the
        exact distinction the typed graph exists to draw, and would make a derivation
        unteachable by silently merging it into the formula it derives.
        """
        for existing_concept, existing_embedding in self._pool:
            if existing_concept.node_type != candidate.node_type:
                continue
            if cosine_similarity(embedding, existing_embedding) >= SIMILARITY_THRESHOLD:
                logger.info(
                    "concept.merged",
                    title=candidate.title,
                    node_type=candidate.node_type,
                    into_concept_id=existing_concept.id,
                )
                return existing_concept, True

        concept = Concept(
            user_id=self.user_id,
            document_id=document_id,
            name=candidate.title,
            summary=candidate.summary,
            node_type=candidate.node_type,
            latex=candidate.latex,
            embedding=encode_embedding(embedding),
            status="active",
        )
        self.db.add(concept)
        self.db.flush()  # assigns concept.id without committing the transaction
        self._pool.append((concept, embedding))
        logger.info("concept.created", title=candidate.title, node_type=candidate.node_type, concept_id=concept.id)
        return concept, False
