from dataclasses import dataclass

from app.config import get_settings
from app.pipeline.math_notation import contains_math, is_math_line
from app.pipeline.parsing.base import ParsedPage


def _target_words() -> int:
    """Chunk size, from settings (CHUNK_TARGET_WORDS). Read per call rather than at import so a
    test or a deployment can change it without reimporting the module."""
    return get_settings().chunk_target_words


@dataclass
class Chunk:
    chunk_index: int
    page_number: int  # starting page of the chunk
    text: str
    contains_math: bool = False


@dataclass
class _Unit:
    """The smallest thing chunking is allowed to move around. A math block is one indivisible
    unit no matter how many lines it spans — splitting a derivation in half across two chunks
    hands the extractor two meaningless fragments instead of one derivation."""

    lines: list[str]
    page_number: int
    is_math: bool

    @property
    def word_count(self) -> int:
        return sum(len(line.split()) for line in self.lines)


def _split_into_units(page: ParsedPage) -> list[_Unit]:
    """Groups a page's lines into prose lines and maximal runs of consecutive math lines."""
    units: list[_Unit] = []
    math_run: list[str] = []

    def flush_math_run() -> None:
        nonlocal math_run
        if math_run:
            units.append(_Unit(lines=math_run, page_number=page.page_number, is_math=True))
            math_run = []

    for line in page.text.split("\n"):
        if is_math_line(line):
            math_run.append(line)
            continue
        flush_math_run()
        if line.strip():
            units.append(_Unit(lines=[line], page_number=page.page_number, is_math=False))
    flush_math_run()
    return units


def _split_oversized_prose(unit: _Unit, target_words: int) -> list[_Unit]:
    """A single prose line longer than a whole chunk (an unwrapped paragraph from a PDF text
    layer) is split on word boundaries. Math is never routed here."""
    words = " ".join(unit.lines).split()
    if len(words) <= target_words:
        return [unit]
    return [
        _Unit(lines=[" ".join(words[offset : offset + target_words])], page_number=unit.page_number, is_math=False)
        for offset in range(0, len(words), target_words)
    ]


def chunk_pages(pages: list[ParsedPage]) -> list[Chunk]:
    """Deterministic, page-anchored, math-preserving chunking — no LLM.

    Greedily packs consecutive pages until the running word count would exceed the target. Two
    properties matter beyond the packing, and neither survived the original word-join version:

    * **Line structure is preserved.** Joining every page on `" "` flattened display equations,
      matrices, and multi-line derivations into a run-on line before the extractor ever saw them.
      In mathematics the line breaks *are* the content — one step per line is what makes a
      derivation a derivation.
    * **Math blocks are atomic.** A chunk boundary is never placed inside a contiguous run of
      math lines, even when that pushes the chunk past the target size. An oversized chunk costs
      tokens; a bisected derivation costs the meaning.
    """
    target_words = _target_words()
    chunks: list[Chunk] = []
    buffer: list[_Unit] = []

    def flush() -> None:
        nonlocal buffer
        if not buffer:
            return
        text = "\n".join(line for unit in buffer for line in unit.lines)
        chunks.append(
            Chunk(
                chunk_index=len(chunks),
                page_number=buffer[0].page_number,
                text=text,
                contains_math=any(unit.is_math for unit in buffer) or contains_math(text),
            )
        )
        buffer = []

    for page in pages:
        for unit in _split_into_units(page):
            for piece in ([unit] if unit.is_math else _split_oversized_prose(unit, target_words)):
                buffered_words = sum(u.word_count for u in buffer)
                if buffer and buffered_words + piece.word_count > target_words:
                    flush()
                buffer.append(piece)

    flush()
    return chunks
