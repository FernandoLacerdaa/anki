"""Study Space metadata generation (IMPROVEMENTS.md).

Every uploaded Study Space gets lightweight metadata generated ONCE during ingestion — a good
title, a one-line description, subject, an estimated study duration, and its dominant topics — and
it is stored permanently. It is never recomputed per request: the library must feel instant, and a
card that triggered an LLM call to render its own title would defeat the entire performance
philosophy.

The title in particular exists to be *better than the filename*: "Bayesian Statistics
Fundamentals", not "lecture7_final_version.pdf".

A difficulty label was generated here originally and has been removed: it was a guess the model
made from concept names alone, it never fed the orchestrator or the Teacher Agent, and a fixed
"Advanced" badge says nothing useful about material the student is actively learning. Note this is
unrelated to the difficulty on expansions/connections (a real teaching signal) or FSRS card
difficulty (the student model's core state) — both untouched.
"""

import json

import structlog
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.llm.base import GenerationRequest
from app.core.llm.factory import get_llm_client
from app.core.retry import retry_async
from app.db.models import Concept, Document

logger = structlog.get_logger()

_SYSTEM_PROMPT = """You are labelling a study space built from a student's uploaded course material.
You are given the concepts extracted from it. Produce concise, accurate metadata a student would
recognise at a glance.

- title: at most 6 words, and it MUST be a real subject-matter title, meaningfully better than a
  filename. "Bayesian Statistics Fundamentals", never "lecture7_final.pdf".
- description: one sentence, what this material covers.
- subject: the academic subject (e.g. "Statistics", "Linear Algebra", "Machine Learning").
- estimated_duration_minutes: a realistic time to study this material well, as an integer.
- dominant_topics: 3 to 6 short topic labels that summarise the material.

Base everything on the concepts provided. Do not invent material that is not represented."""

METADATA_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "<=6 words, a real subject title, better than any filename"},
        "description": {"type": "string", "description": "one sentence"},
        "subject": {"type": "string"},
        "estimated_duration_minutes": {"type": "integer"},
        "dominant_topics": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 6},
    },
    "required": ["title", "description", "subject", "estimated_duration_minutes", "dominant_topics"],
    "additionalProperties": False,
}


@retry_async(attempts=3)
async def _generate_metadata(filename: str, concept_names: list[str]) -> dict:
    concept_list = ", ".join(concept_names[:60]) if concept_names else "(none extracted)"
    user_message = (
        f"Original filename (do not just reuse it): {filename}\n"
        f"Extracted concepts ({len(concept_names)} total): {concept_list}\n\n"
        "Produce the study space metadata."
    )
    request = GenerationRequest(
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
        max_tokens=512,
        # A title, a one-line description and a subject label from a list of concept names —
        # mechanical enough for the fast model. Unset LLM_FAST_MODEL keeps the default model.
        model=get_settings().llm_fast_model,
    )
    return await get_llm_client().generate_structured(request, METADATA_JSON_SCHEMA)


async def generate_and_store_metadata(db: Session, document_id: str) -> Document | None:
    """Generates the study-space metadata for a document and stores it. Also records the concept
    count (a cheap denormalization so the library never has to COUNT concepts per card). Caller
    commits. Returns the updated document, or None if it vanished."""
    document = db.get(Document, document_id)
    if document is None:
        return None

    concept_names = [
        name
        for (name,) in db.query(Concept.name).filter(Concept.document_id == document_id, Concept.status == "active").all()
    ]

    raw = await _generate_metadata(document.filename or "untitled", concept_names)

    document.title = raw["title"][:128]
    document.description = raw["description"]
    document.subject = raw["subject"]
    document.estimated_duration_minutes = int(raw["estimated_duration_minutes"])
    document.dominant_topics = json.dumps(raw["dominant_topics"])
    document.concept_count = len(concept_names)

    logger.info("study_space.metadata_generated", document_id=document_id, title=document.title, concepts=len(concept_names))
    return document
