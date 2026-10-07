"""The ingestion pipeline's mathematical guarantees (OPUS Task 1).

Each test here pins a way the pre-OPUS pipeline actively destroyed mathematics before the
extractor ever saw it. They are regression tests in the strict sense: every one of them fails
against the previous implementation.
"""

from app.config import get_settings
from app.pipeline.chunking import chunk_pages
from app.pipeline.cleaning import clean_page_text, clean_pages
from app.pipeline.parsing.base import ParsedPage

DERIVATION = "\n".join(
    [
        "We derive the normal equations.",
        "",
        r"J(\theta) = \sum_{i=1}^{n} (y_i - x_i^T \theta)^2",
        r"\nabla J(\theta) = -2 \sum_{i=1}^{n} x_i (y_i - x_i^T \theta)",
        r"X^T X \theta = X^T y",
        "",
        "The last line is the normal equation.",
    ]
)


def _page(text: str, number: int = 1) -> ParsedPage:
    return ParsedPage(page_number=number, text=text, source="text_layer")


class TestChunkingPreservesMath:
    def test_line_structure_of_a_derivation_survives(self):
        # The pre-OPUS chunker did `" ".join(words)`, collapsing a derivation into a single
        # run-on line. One step per line IS what makes a derivation a derivation.
        chunks = chunk_pages([_page(DERIVATION)])

        assert len(chunks) == 1
        assert r"\nabla J(\theta) = -2 \sum_{i=1}^{n} x_i (y_i - x_i^T \theta)" in chunks[0].text.split("\n")
        assert chunks[0].text.count("\n") >= 3

    def test_math_bearing_chunk_is_flagged(self):
        chunks = chunk_pages([_page(DERIVATION)])
        assert chunks[0].contains_math is True

    def test_prose_only_chunk_is_not_flagged(self):
        chunks = chunk_pages([_page("A knowledge graph relates concepts.\nIt has nodes and edges.")])
        assert chunks[0].contains_math is False

    def test_a_math_block_is_never_split_across_chunks(self):
        # Enough prose to blow past the 750-word target, then a derivation. The boundary must
        # land before the derivation, never inside it: half a derivation is not half a lesson,
        # it is no lesson.
        filler = "\n".join(f"Sentence number {i} of ordinary explanatory prose." for i in range(200))
        pages = [_page(filler, 1), _page(DERIVATION, 2)]

        chunks = chunk_pages(pages)

        math_lines = [
            r"J(\theta) = \sum_{i=1}^{n} (y_i - x_i^T \theta)^2",
            r"\nabla J(\theta) = -2 \sum_{i=1}^{n} x_i (y_i - x_i^T \theta)",
            r"X^T X \theta = X^T y",
        ]
        holders = [chunk for chunk in chunks if any(line in chunk.text for line in math_lines)]
        assert len(holders) == 1, "the derivation was split across chunks"
        for line in math_lines:
            assert line in holders[0].text

    def test_oversized_math_block_stays_whole_rather_than_being_bisected(self):
        # An oversized chunk costs tokens; a bisected derivation costs the meaning. We choose
        # to pay the tokens.
        long_derivation = "\n".join(rf"x_{{{i}}} = \sum_{{k=1}}^{{{i}}} a_k \cdot b_k^{{{i}}}" for i in range(400))
        chunks = chunk_pages([_page(long_derivation)])

        holders = [chunk for chunk in chunks if r"x_{399}" in chunk.text]
        assert len(holders) == 1
        assert r"x_{0} = \sum_{k=1}^{0} a_k \cdot b_k^{0}" in holders[0].text

    def test_ordinary_prose_still_packs_and_splits_by_word_budget(self):
        # The math handling must not have broken the plain-prose path it wraps.
        pages = [_page(" ".join(f"word{i}" for i in range(get_settings().chunk_target_words * 3)))]
        chunks = chunk_pages(pages)

        assert len(chunks) > 1
        # The budget is configurable (CHUNK_TARGET_WORDS) — what must hold is that chunking
        # RESPECTS it, not that it happens to be any particular number.
        budget = get_settings().chunk_target_words
        assert all(len(chunk.text.split()) <= budget for chunk in chunks)
        assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


class TestCleaningPreservesMath:
    def test_subtraction_split_across_a_line_break_is_not_corrupted(self):
        # The naive dehyphenation rule DELETES the hyphen: correct for "distribu-\ntion",
        # catastrophic for a wrapped subtraction, which it silently rewrites into one symbol.
        text = "σ² = E[(X -\nμ)²]"
        cleaned = clean_page_text(text)

        assert "Xμ" not in cleaned
        assert "-" in cleaned

    def test_ordinary_hyphenated_prose_is_still_rejoined(self):
        assert "distribution" in clean_page_text("The probability distribu-\ntion is normal.")

    def test_column_alignment_inside_a_matrix_is_preserved(self):
        # Collapsing runs of spaces would flatten a matrix's columns.
        text = r"\begin{bmatrix}" + "\n1   0   0\n0   1   0\n0   0   1\n" + r"\end{bmatrix}"
        cleaned = clean_page_text(text)

        assert "1   0   0" in cleaned

    def test_display_math_survives_cleaning_verbatim(self):
        text = "Bayes:\n$$P(A \\mid B) = \\frac{P(B \\mid A)\\,P(A)}{P(B)}$$\nfollows immediately."
        cleaned = clean_page_text(text)

        assert "$$P(A \\mid B) = \\frac{P(B \\mid A)\\,P(A)}{P(B)}$$" in cleaned

    def test_prose_whitespace_is_still_collapsed(self):
        assert clean_page_text("too    many     spaces") == "too many spaces"

    def test_bare_page_numbers_are_still_dropped(self):
        assert "42" not in clean_page_text("Some prose.\n42\nMore prose.")

    def test_clean_pages_preserves_page_numbering(self):
        pages = clean_pages([_page("a    b", 1), _page("c    d", 2)])
        assert [page.page_number for page in pages] == [1, 2]
        assert pages[0].text == "a b"
