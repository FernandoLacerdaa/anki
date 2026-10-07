"""LaTeX → Unicode rendering (CORRECT.md Task 2).

Covers every notation category the sprint calls out: inline/display equations, fractions,
super/subscripts, Greek, summations, matrices, vectors, limits, integrals, optimization,
probability, statistics, and piecewise. The bar is "readable on a plain-text watch label", not
"typeset" — so assertions check that the defining glyphs are present and that no raw LaTeX
control sequences leak through, rather than pinning an exact string.
"""

from app.core.latex_render import render_inline_math, render_latex, render_prose


def _no_raw_latex(s: str) -> bool:
    # A backslash-command or an unresolved brace surviving is the failure mode we're guarding.
    return "\\" not in s and "{" not in s and "}" not in s


class TestSymbols:
    def test_greek_lowercase(self):
        assert render_latex(r"\alpha + \beta = \gamma") == "α + β = γ"
        assert render_latex(r"\theta") == "θ"
        assert render_latex(r"\sigma^2") == "σ²"

    def test_greek_uppercase(self):
        assert render_latex(r"\Sigma \Delta \Omega") == "Σ Δ Ω"

    def test_operators_and_relations(self):
        assert render_latex(r"a \leq b \geq c \neq d") == "a ≤ b ≥ c ≠ d"
        assert render_latex(r"x \in \mathbb{R}") == "x ∈ ℝ"
        assert render_latex(r"\forall x \exists y") == "∀ x ∃ y"


class TestScripts:
    def test_superscript_digits(self):
        assert render_latex("x^2") == "x²"
        assert render_latex("x^{10}") == "x¹⁰"

    def test_subscript_digits_and_letters(self):
        assert render_latex("x_1") == "x₁"
        assert render_latex("x_i") == "xᵢ"

    def test_transpose_superscript(self):
        assert render_latex("X^T") == "Xᵀ"

    def test_superscript_with_parens_and_letter(self):
        # (, ), and k all have superscript glyphs, so this renders fully rather than falling back.
        assert render_latex("x^{(k)}") == "x⁽ᵏ⁾"

    def test_truly_unmappable_script_falls_back_to_parens_not_raw(self):
        # A capital with no superscript glyph forces the readable fallback instead of raw LaTeX.
        out = render_latex("x^{AB}")
        assert _no_raw_latex(out)
        assert "(AB)" in out  # e.g. x^(AB)


class TestFractions:
    def test_simple_fraction(self):
        assert render_latex(r"\frac{a}{b}") == "a/b"

    def test_fraction_parenthesises_multichar_parts(self):
        assert render_latex(r"\frac{a+b}{c}") == "(a+b)/c"

    def test_nested_fraction_resolves(self):
        out = render_latex(r"\frac{1}{\frac{a}{b}}")
        assert _no_raw_latex(out)


class TestBigOperators:
    def test_summation_with_bounds(self):
        out = render_latex(r"\sum_{i=1}^{n} x_i")
        assert out.startswith("∑")
        assert _no_raw_latex(out)

    def test_integral(self):
        out = render_latex(r"\int_0^1 x \, dx")
        assert "∫" in out
        assert _no_raw_latex(out)

    def test_product_and_limit(self):
        assert "∏" in render_latex(r"\prod_{i} a_i")
        assert "→" in render_latex(r"\lim_{n \to \infty}")
        assert "∞" in render_latex(r"\lim_{n \to \infty}")


class TestAccentsAndVectors:
    def test_hat_becomes_combining_accent(self):
        out = render_latex(r"\hat{\theta}")
        assert "θ" in out
        assert _no_raw_latex(out)

    def test_the_ols_estimator_renders_readably(self):
        # The canonical example from the whole math-awareness effort.
        out = render_latex(r"\hat{\theta} = (X^T X)^{-1} X^T y")
        assert _no_raw_latex(out)
        assert "θ" in out and "ᵀ" in out and "⁻¹" in out

    def test_vector_and_bar(self):
        assert _no_raw_latex(render_latex(r"\vec{x}"))
        assert _no_raw_latex(render_latex(r"\bar{x}"))


class TestEnvironmentsAndDelimiters:
    def test_strips_inline_math_delimiters(self):
        assert render_latex(r"$x^2$") == "x²"
        assert render_latex(r"\(x^2\)") == "x²"

    def test_strips_display_math_delimiters(self):
        assert render_latex(r"$$a+b$$") == "a+b"
        assert render_latex(r"\[a+b\]") == "a+b"

    def test_matrix_environment_degrades_readably(self):
        out = render_latex(r"\begin{bmatrix} 1 & 0 \\ 0 & 1 \end{bmatrix}")
        assert _no_raw_latex(out)
        assert "1" in out and "0" in out

    def test_left_right_sizing_is_removed(self):
        assert render_latex(r"\left( x \right)") == "( x )"


class TestNotationDomains:
    def test_probability(self):
        out = render_latex(r"P(A \mid B) = \frac{P(B \mid A) P(A)}{P(B)}")
        assert _no_raw_latex(out)
        assert "P(A" in out

    def test_optimization(self):
        out = render_latex(r"\min_{\theta} \sum_{i} (y_i - x_i^T \theta)^2")
        assert _no_raw_latex(out)
        assert "∑" in out

    def test_piecewise_cases_degrade_readably(self):
        out = render_latex(r"f(x) = \begin{cases} 1 & x > 0 \\ 0 & x \leq 0 \end{cases}")
        assert _no_raw_latex(out)
        assert "≤" in out


class TestWatchSafeGlyphs:
    """Every emitted glyph must exist in a watch font. Plane-1 math alphanumerics (𝔼) and the
    U+27E8 angle brackets render as tofu boxes on most Wear OS fonts — the 'unusual symbols'
    failure the user reported — so the renderer is pinned to the Basic Multilingual Plane."""

    def test_output_never_contains_plane1_characters(self):
        for expr in [r"\mathbb{E}[X]", r"\mathbb{R}^n", r"\mathbb{P}(A)", r"\langle x, y \rangle"]:
            out = render_latex(expr)
            assert all(ord(ch) <= 0xFFFF for ch in out), f"Plane-1 glyph would be tofu: {out!r}"

    def test_expectation_falls_back_to_plain_e(self):
        assert render_latex(r"\mathbb{E}[X^2]") == "E[X²]"

    def test_bmp_letterlike_sets_are_kept(self):
        # ℝ ℕ ℤ ℚ ℙ are BMP letterlike symbols with wide font support — they stay.
        assert render_latex(r"x \in \mathbb{R}") == "x ∈ ℝ"
        assert render_latex(r"\mathbb{P}(A) \geq 0") == "ℙ(A) ≥ 0"

    def test_angle_brackets_become_ascii(self):
        assert render_latex(r"\langle x, y \rangle") == "< x, y >"


class TestTransposeAndRoots:
    def test_top_is_a_transpose_not_a_fake_exponent(self):
        # Regression: ^{\top} used to render as ᵗᵒᵖ — "X to the power of top".
        assert render_latex(r"X^{\top} y") == "Xᵀ y"
        assert render_latex(r"X^\top y") == "Xᵀ y"

    def test_normal_equations_with_top(self):
        out = render_latex(r"X^{\top} X \theta = X^{\top} y")
        assert out == "Xᵀ X θ = Xᵀ y"

    def test_sqrt_argument_is_parenthesised(self):
        assert render_latex(r"\sqrt{2\pi\sigma^2}") == "√(2πσ²)"

    def test_single_char_sqrt_stays_tight(self):
        assert render_latex(r"\sqrt{2}") == "√2"

    def test_operatorname_unwraps(self):
        assert render_latex(r"\operatorname{Var}(X) \geq 0") == "Var(X) ≥ 0"


class TestRenderProse:
    """Prose as the model actually writes it (the real leak): undelimited LaTeX fragments and
    markdown artifacts previously reached the watch raw."""

    def test_bare_greek_command_in_a_sentence(self):
        out = render_prose(r"The estimator \theta minimizes the loss.")
        assert out == "The estimator θ minimizes the loss."

    def test_undelimited_expression_with_scripts(self):
        out = render_prose(r"Setting (y_i - x_i^T \theta)^2 to zero gives the solution.")
        assert "\\" not in out
        assert "(yᵢ - xᵢᵀ θ)²" in out

    def test_markdown_bold_and_code_are_stripped(self):
        assert render_prose("The **key insight** is `variance`.") == "The key insight is variance."

    def test_bullet_dashes_become_bullets(self):
        assert render_prose("- first\n- second") == "• first\n• second"

    def test_snake_case_identifiers_survive(self):
        # `_` only converts when it terminates a token (x_i), never inside snake_case.
        text = "The content_type and study_space_id fields are unchanged."
        assert render_prose(text) == text

    def test_subscript_at_token_end_converts(self):
        assert render_prose("Compare x_i with x_j for each pair.") == "Compare xᵢ with xⱼ for each pair."

    def test_caret_scripts_convert_in_prose(self):
        assert render_prose("The variance sigma^2 grows as n^3.") == "The variance sigma² grows as n³."

    def test_plain_prose_is_untouched(self):
        text = "An ordinary sentence with no mathematics at all."
        assert render_prose(text) == text

    def test_stray_unpaired_delimiters_are_cleaned(self):
        out = render_prose(r"The value \(\sigma^2 grows without bound.")
        assert "\\" not in out and "σ²" in out


class TestInlineMathInProse:
    """The Teacher Agent sometimes embeds notation in prose instead of the latex field; that inline
    math must render too, or it reaches the watch as raw LaTeX (the real defect behind Task 2)."""

    def test_renders_inline_paren_delimited_math(self):
        out = render_inline_math(r"The basis for squares in \((y_i - x_i^T \theta)^2\) is least squares.")
        assert "\\" not in out
        assert "θ" in out and "²" in out
        assert out.startswith("The basis for squares in ")  # prose preserved

    def test_renders_dollar_delimited_math(self):
        out = render_inline_math(r"We assume $\sigma^2$ is constant.")
        assert out == "We assume σ² is constant."

    def test_renders_display_dollar_math(self):
        assert render_inline_math(r"Result: $$\sum_i x_i$$ done.").startswith("Result: ∑")

    def test_prose_without_math_is_untouched(self):
        text = "Just ordinary prose, no dollars or backslashes."
        assert render_inline_math(text) is text or render_inline_math(text) == text

    def test_multiple_spans_in_one_sentence(self):
        out = render_inline_math(r"From \(\alpha\) to \(\beta\).")
        assert out == "From α to β."


class TestRobustness:
    def test_empty_and_plain_text(self):
        assert render_latex("") == ""
        assert render_latex("just words") == "just words"

    def test_unknown_command_keeps_its_name_not_a_slash(self):
        out = render_latex(r"\argmax_{x} f(x)")
        assert "\\" not in out
        assert "argmax" in out

    def test_is_pure_and_cached(self):
        # Same input twice → identical output (also exercises the lru_cache path).
        expr = r"\sum_{i=1}^{n} \alpha_i x_i^2"
        assert render_latex(expr) == render_latex(expr)


class TestNestedFractionsAndRoots:
    """A real lesson reached the watch as `∏ᵢ₌₁ⁿ frac1√(2πσ²)`: a radical inside a fraction was never
    resolved as a fraction, and the leftover lost its backslash and braces."""

    def test_root_inside_a_fraction(self):
        assert render_latex(r"\frac{1}{\sqrt{2\pi\sigma^2}}") == "1/√(2πσ²)"

    def test_fraction_inside_a_root(self):
        assert render_latex(r"\sqrt{\frac{a}{b}}") == "√(a/b)"

    def test_unbraced_short_form(self):
        assert render_latex(r"\frac1{\sqrt{2\pi\sigma^2}}") == "1/√(2πσ²)"
        assert render_latex(r"\frac12") == "1/2"

    def test_the_gaussian_likelihood_from_a_real_lesson(self):
        out = render_latex(
            r"\prod_{i=1}^n \frac{1}{\sqrt{2\pi\sigma^2}} \exp\left(-\frac{1}{2\sigma^2}(y_i - x_i^T\theta)^2\right)"
        )
        assert "frac" not in out
        assert "1/√(2πσ²)" in out
        assert "1/(2σ²)" in out

    def test_in_prose_too(self):
        out = render_prose(r"is $L(\theta) = \prod_{i=1}^n \frac{1}{\sqrt{2\pi\sigma^2}}$ for the data.")
        assert "frac" not in out
        assert "1/√(2πσ²)" in out

    def test_an_already_bracketed_part_is_not_bracketed_twice(self):
        assert render_latex(r"\frac{(a+b)}{2}") == "(a+b)/2"
