import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class Concept(Base):
    """A node in the knowledge graph.

    `node_type` generalizes this table into the fuller ontology (formula, theorem, proof, …)
    without a `knowledge_nodes` rewrite: every pre-existing row is a `concept`, which is also the
    default, so every query written before this column existed keeps returning what it always did.
    """

    __tablename__ = "concepts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    document_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("documents.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(512))
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # concept | formula | theorem | lemma | definition | proof | derivation |
    # optimization_objective | algorithm  (see pipeline/extraction/schemas.py NODE_TYPES)
    node_type: Mapped[str] = mapped_column(String(32), default="concept", server_default="concept", index=True)
    # Verbatim notation for a mathematical node — the formula's actual statement, preserved as
    # written rather than paraphrased into prose. NULL for ordinary prose concepts.
    latex: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    # draft -> active -> merged -> archived
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)
    merged_into_concept_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("concepts.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConceptDimension(Base):
    """Sparse, JIT-populated: a row only exists once a dimension has actually been generated."""

    __tablename__ = "concept_dimensions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    # e.g. definition, intuition, formula, real_world_application, common_misconception, analogy, connection, why_it_matters
    dimension_type: Mapped[str] = mapped_column(String(64), index=True)
    content: Mapped[str] = mapped_column(Text)
    # grounded | inferred | general_knowledge
    grounding: Mapped[str] = mapped_column(String(32), default="inferred")
    model_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConceptEdge(Base):
    __tablename__ = "concept_edges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    from_concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    to_concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    # Conceptual: prerequisite | generalizes | specializes | sibling | application | contrasts
    # Mathematical: derives_from | depends_on | special_case_of | equivalent_to |
    #               introduces_assumption   (see pipeline/extraction/schemas.py RELATION_TYPES)
    relation_type: Mapped[str] = mapped_column(String(32), index=True)
    label: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Misconception(Base):
    __tablename__ = "misconceptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    concept_id: Mapped[str] = mapped_column(String(36), ForeignKey("concepts.id"), index=True)
    description: Mapped[str] = mapped_column(Text)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
