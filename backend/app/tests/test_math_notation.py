from app.pipeline.math_notation import (
    contains_math,
    find_math_spans,
    is_math_line,
    mask_math,
    symbol_density,
    unmask_math,
)


class TestIsMathLine:
    def test_detects_latex_commands_without_delimiters(self):
        # OCR and copy-paste routinely strip the $ delimiters but keep the commands.
        assert is_math_line(r"\frac{\partial L}{\partial w} = 0")

    def test_detects_unicode_notation_from_a_pdf_text_layer(self):
        # This is how most real lecture-note math actually reaches the pipeline.
        assert is_math_line("σ² = E[(X − μ)²]")
        assert is_math_line("∑ᵢ wᵢxᵢ ≥ θ")

    def test_detects_display_math_delimiters(self):
        assert is_math_line(r"$$ P(A \mid B) = \frac{P(B \mid A)P(A)}{P(B)} $$")

    def test_detects_numbered_equation(self):
        assert is_math_line("L(θ) = -∑ log p(x|θ)      (3.1)")

    def test_prose_is_not_math(self):
        assert not is_math_line("The variance measures how far values spread from the mean.")
        assert not is_math_line("")

    def test_prose_mentioning_a_number_is_not_math(self):
        # Guards the false-positive direction: wrongly calling prose "math" would glue unrelated
        # paragraphs into one indivisible chunk.
        assert not is_math_line("In 1763 Bayes published an essay on chance.")

    def test_prose_with_an_equals_sign_but_no_notation_is_not_math(self):
        assert not is_math_line("Setting the learning rate = high can destabilize training.")


class TestSymbolDensity:
    def test_empty_text_is_zero_not_a_crash(self):
        assert symbol_density("") == 0.0
        assert symbol_density("   ") == 0.0

    def test_pure_prose_has_no_math_density(self):
        assert symbol_density("hello world") == 0.0

    def test_notation_has_positive_density(self):
        assert symbol_density("∑∫∂") > 0.5


class TestContainsMath:
    def test_finds_math_anywhere_in_a_block(self):
        text = "We now derive the estimator.\n\nθ̂ = argmin ∑ (yᵢ − xᵢᵀθ)²\n\nThis is the normal equation."
        assert contains_math(text)

    def test_pure_prose_block(self):
        assert not contains_math("A knowledge graph relates concepts to one another.\nNothing more.")


class TestMaskMath:
    def test_masks_and_restores_display_math_exactly(self):
        text = r"Bayes: $$P(A|B) = \frac{P(B|A)P(A)}{P(B)}$$ follows from conditional probability."
        masked, originals = mask_math(text)

        assert "$$" not in masked  # the regexes in cleaning.py must not be able to see it
        assert len(originals) == 1
        assert unmask_math(masked, originals) == text

    def test_roundtrip_is_lossless_for_multiple_spans(self):
        text = r"First $a^2 + b^2 = c^2$ then \[ \int_0^1 x \, dx = \tfrac12 \] done."
        masked, originals = mask_math(text)

        assert len(originals) == 2
        assert unmask_math(masked, originals) == text

    def test_environments_spanning_lines_are_one_span(self):
        text = "Given:\n\\begin{align}\nx &= 1 \\\\\ny &= 2\n\\end{align}\nDone."
        spans = find_math_spans(text)

        assert len(spans) == 1
        assert "align" in text[spans[0].start : spans[0].end]

    def test_display_math_wins_over_inline_math_inside_it(self):
        # $$...$$ must not be shredded into two $...$ spans.
        text = "$$x = 1$$"
        assert len(find_math_spans(text)) == 1

    def test_text_without_math_is_returned_untouched(self):
        text = "No mathematics here at all."
        masked, originals = mask_math(text)

        assert masked == text
        assert originals == []
        assert unmask_math(masked, originals) == text

    def test_unmask_tolerates_a_mangled_placeholder(self):
        # A corrupted placeholder should degrade to visible junk in one chunk, never abort an
        # entire ingestion run.
        assert unmask_math("\x00MATH7\x00", ["only-one"]) == "\x00MATH7\x00"
