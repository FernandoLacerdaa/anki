import re

from app.pipeline.parsing.base import ParsedPage

_PAGE_NUMBER_LINE = re.compile(r"^\s*\d{1,4}\s*$")
_HYPHEN_LINEBREAK = re.compile(r"(\w)-\n(\w)")
_MULTI_BLANK_LINES = re.compile(r"\n{3,}")
_MULTI_SPACES = re.compile(r"[ \t]{2,}")


def clean_page_text(text: str) -> str:
    """Deterministic normalization — no LLM. Fixes hyphenation across line breaks, drops
    bare page-number lines, collapses excess whitespace. Header/footer stripping beyond bare
    page numbers is deferred (would need cross-page frequency analysis) — documented limitation."""
    text = _HYPHEN_LINEBREAK.sub(r"\1\2", text)
    lines = [line for line in text.split("\n") if not _PAGE_NUMBER_LINE.match(line)]
    text = "\n".join(lines)
    text = _MULTI_SPACES.sub(" ", text)
    text = _MULTI_BLANK_LINES.sub("\n\n", text)
    return text.strip()


def clean_pages(pages: list[ParsedPage]) -> list[ParsedPage]:
    return [page.model_copy(update={"text": clean_page_text(page.text)}) for page in pages]
