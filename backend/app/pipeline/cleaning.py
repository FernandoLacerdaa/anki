import re

from app.pipeline.math_notation import is_math_line, mask_math, unmask_math
from app.pipeline.parsing.base import ParsedPage

_PAGE_NUMBER_LINE = re.compile(r"^\s*\d{1,4}\s*$")
_HYPHEN_LINEBREAK = re.compile(r"(\w)-\n(\w)")
_MULTI_BLANK_LINES = re.compile(r"\n{3,}")
_MULTI_SPACES = re.compile(r"[ \t]{2,}")


def _dehyphenate_prose(text: str) -> str:
    """Rejoins words split across a line break — but never across a mathematical line.

    The naive rule (`(\\w)-\\n(\\w)` -> `\\1\\2`) *deletes the hyphen*, which is correct for
    "distribu-\\ntion" and silently wrong for mathematics, where a subtraction wrapped at the
    margin ("x -\\n y") would be rewritten into the single symbol "xy". Delimited math is already
    masked by the caller; this guards the undelimited notation that masking can't see.
    """

    def join(match: re.Match[str]) -> str:
        line_start = text.rfind("\n", 0, match.start()) + 1
        line_end = text.find("\n", match.end())
        before = text[line_start : match.end(1) + 1]
        after = text[match.start(2) : line_end if line_end != -1 else len(text)]
        if is_math_line(before) or is_math_line(after):
            return match.group(0)
        return match.group(1) + match.group(2)

    return _HYPHEN_LINEBREAK.sub(join, text)


def clean_page_text(text: str) -> str:
    """Deterministic normalization — no LLM. Fixes hyphenation across line breaks, drops
    bare page-number lines, collapses excess whitespace. Header/footer stripping beyond bare
    page numbers is deferred (would need cross-page frequency analysis) — documented limitation.

    Mathematics is preserved verbatim: delimited math is masked out before any regex runs, and
    the line-level rules below skip lines that read as notation. Whitespace carries meaning in
    a derivation or a matrix (column alignment, one step per line); collapsing it the way we do
    for prose destroys exactly the structure the Teacher Agent needs in order to explain *why*
    a formula has the shape it does.
    """
    text, math_originals = mask_math(text)

    text = _dehyphenate_prose(text)

    kept_lines = []
    for line in text.split("\n"):
        if _PAGE_NUMBER_LINE.match(line):
            continue
        # Collapsing runs of spaces would flatten the column alignment of a matrix and the
        # indentation that marks each step of a derivation, so prose-only.
        kept_lines.append(line if is_math_line(line) else _MULTI_SPACES.sub(" ", line))

    text = "\n".join(kept_lines)
    text = _MULTI_BLANK_LINES.sub("\n\n", text)
    return unmask_math(text.strip(), math_originals)


def clean_pages(pages: list[ParsedPage]) -> list[ParsedPage]:
    return [page.model_copy(update={"text": clean_page_text(page.text)}) for page in pages]
