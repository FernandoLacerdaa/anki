from dataclasses import dataclass

from app.pipeline.parsing.base import ParsedPage

_TARGET_WORDS_PER_CHUNK = 750  # ~500-1000 tokens


@dataclass
class Chunk:
    chunk_index: int
    page_number: int  # starting page of the chunk
    text: str


def chunk_pages(pages: list[ParsedPage]) -> list[Chunk]:
    """Deterministic, page-anchored chunking — no LLM. Greedily packs consecutive pages until
    the running word count would exceed the target; a single page longer than the target is
    split further by word count within that page."""
    chunks: list[Chunk] = []
    buffer_words: list[str] = []
    buffer_start_page: int | None = None

    def flush():
        nonlocal buffer_words, buffer_start_page
        if buffer_words:
            chunks.append(Chunk(chunk_index=len(chunks), page_number=buffer_start_page, text=" ".join(buffer_words)))
        buffer_words = []
        buffer_start_page = None

    for page in pages:
        words = page.text.split()
        if not words:
            continue
        if buffer_start_page is None:
            buffer_start_page = page.page_number

        offset = 0
        while offset < len(words):
            remaining_capacity = _TARGET_WORDS_PER_CHUNK - len(buffer_words)
            if remaining_capacity <= 0:
                flush()
                buffer_start_page = page.page_number
                remaining_capacity = _TARGET_WORDS_PER_CHUNK

            take = words[offset : offset + remaining_capacity]
            buffer_words.extend(take)
            offset += len(take)

    flush()
    return chunks
