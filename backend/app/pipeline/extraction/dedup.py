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

    def __init__(self, db: Session, user_id: str, embedding_client: EmbeddingClient) -> None:
        self.db = db
        self.user_id = user_id
        self.embedding_client = embedding_client
        existing = (
            db.query(Concept)
            .filter(Concept.user_id == user_id, Concept.status == "active", Concept.embedding.isnot(None))
            .all()
        )
        self._pool: list[tuple[Concept, list[float]]] = [
            (concept, decode_embedding(concept.embedding)) for concept in existing
        ]

    def resolve(self, candidate: CandidateConcept, document_id: str) -> tuple[Concept, bool]:
        """Returns (concept, was_merged).

        Merging is gated on matching `node_type`, not similarity alone. "Bayes' Rule" (formula)
        and "Proof of Bayes' Rule" (proof) sit far above the similarity threshold — they are
        *about* the same mathematics — but they are different educational objects: one is a
        statement to recall, the other an argument to follow. Collapsing them would erase the
        exact distinction the typed graph exists to draw, and would make a derivation
        unteachable by silently merging it into the formula it derives.
        """
        embedding = self.embedding_client.embed([f"{candidate.node_type} {candidate.title}: {candidate.summary}"])[0]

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
