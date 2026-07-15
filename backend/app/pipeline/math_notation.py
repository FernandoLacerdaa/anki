"""Deterministic mathematical-notation detection — no LLM, no OCR.

The ingestion pipeline used to be actively hostile to mathematics: `chunk_pages` joined every
page on `" "`, so a display equation, a matrix, or a multi-line derivation was flattened into a
single run-on line before the extractor ever saw it. Whitespace *is* semantics in mathematics —
losing the line structure of a derivation loses the derivation.

This module is the shared primitive that lets `cleaning.py` and `chunking.py` recognize a math
region and leave it intact. It is deliberately regex/heuristic-based rather than a real LaTeX
parser: input arrives from a PDF text layer or from OCR, where notation is frequently *not*
well-formed LaTeX, so a strict parser would reject exactly the messy real-world math we most
need to preserve.
"""

import re
from dataclasses import dataclass

# Explicit LaTeX delimiters, longest-first so $$ wins over $ and \[ isn't read as an escape.
# Each pattern is DOTALL: display math legitimately spans lines, and that's the whole point.
_DELIMITED_MATH_PATTERNS = [
    re.compile(r"\\begin\{(equation|align|gather|multline|eqnarray|displaymath|array|[bBpvV]?matrix|cases|split)\*?\}.*?\\end\{\1\*?\}", re.DOTALL),
    re.compile(r"\$\$.*?\$\$", re.DOTALL),
    re.compile(r"\\\[.*?\\\]", re.DOTALL),
    re.compile(r"\\\(.*?\\\)", re.DOTALL),
    re.compile(r"(?<!\$)\$(?!\$).+?(?<!\$)\$(?!\$)", re.DOTALL),
]

# Notation that survives PDF text extraction as Unicode rather than LaTeX. This is how most
# real lecture-note math actually reaches us — a text-layer PDF yields "∑" and "σ²", not "\sum".
_MATH_SYMBOLS = set(
    "∑∏∫∮∂∇√∞≤≥≠≈≡≅∝±∓×÷⋅∈∉⊂⊆⊃⊇∪∩∅∀∃¬∧∨→←↔⇒⇐⇔↦∴∵⊕⊗⊥∥∠°′″"
    "αβγδεζηθικλμνξπρςστυφχψωΓΔΘΛΞΠΣΦΨΩ"
    "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎"
    "ℝℕℤℚℂ𝔼ℙ"
)

# LaTeX command names that mark a line as mathematical even without surrounding delimiters —
# OCR and copy-paste routinely strip the delimiters but keep the commands.
_MATH_COMMANDS = re.compile(
    r"\\(frac|sum|prod|int|iint|oint|lim|sqrt|partial|nabla|infty|cdot|times|div|pm|mp"
    r"|leq|geq|neq|approx|equiv|propto|in|notin|subset|subseteq|cup|cap|emptyset"
    r"|forall|exists|neg|land|lor|rightarrow|leftarrow|leftrightarrow|Rightarrow|mapsto"
    r"|alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|iota|kappa|lambda"
    r"|mu|nu|xi|pi|rho|sigma|tau|upsilon|phi|varphi|chi|psi|omega"
    r"|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Phi|Psi|Omega"
    r"|mathbb|mathcal|mathbf|mathrm|operatorname|argmin|argmax|min|max|log|ln|exp|sin|cos|tan"
    r"|hat|bar|tilde|vec|dot|ddot|begin|end|left|right|text|quad|qquad)\b"
)

# A numbered equation line, e.g. "(3.1)" or "(12)" trailing a formula — a strong display-math
# signal, and the reason cleaning must not treat a lone "(12)" as page furniture.
_EQUATION_NUMBER = re.compile(r"\(\s*\d+(\.\d+)*\s*\)\s*$")

# "x = ..." / "L(θ) = ..." — an assignment whose left side looks like a symbol, not a sentence.
# Requires the left side to be short and free of sentence punctuation, so prose containing an
# "=" (rare) doesn't get misread as an equation.
_ASSIGNMENT = re.compile(r"^[^.!?:;]{0,40}[A-Za-z\)\]}Ͱ-Ͽ][\s]*=[\s]*[^=]")

_MIN_SYMBOL_DENSITY = 0.04  # fraction of non-space chars that must be math glyphs
_MIN_SYMBOLS_IN_LINE = 2


@dataclass(frozen=True)
class MathSpan:
    """A half-open [start, end) region of the source text that must survive intact."""

    start: int
    end: int

    def overlaps(self, other: "MathSpan") -> bool:
        return self.start < other.end and other.start < self.end


def _symbol_count(text: str) -> int:
    return sum(1 for char in text if char in _MATH_SYMBOLS)


def symbol_density(text: str) -> float:
    """Fraction of non-whitespace characters that are mathematical glyphs. 0.0 for empty text."""
    dense = [char for char in text if not char.isspace()]
    if not dense:
        return 0.0
    return _symbol_count(text) / len(dense)


def is_math_line(line: str) -> bool:
    """Whether a single line reads as mathematics rather than prose.

    Used by chunking to decide what must not be torn apart. Errs toward false: wrongly calling a
    prose line "math" would glue unrelated paragraphs together, whereas missing one math line
    only costs us the protection we had before this module existed.
    """
    stripped = line.strip()
    if not stripped:
        return False

    if _MATH_COMMANDS.search(stripped):
        return True
    if any(pattern.search(stripped) for pattern in _DELIMITED_MATH_PATTERNS):
        return True
    if _EQUATION_NUMBER.search(stripped) and (_symbol_count(stripped) or "=" in stripped):
        return True

    symbols = _symbol_count(stripped)
    if symbols >= _MIN_SYMBOLS_IN_LINE and symbol_density(stripped) >= _MIN_SYMBOL_DENSITY:
        return True
    # A short assignment carrying at least one math glyph: "σ² = E[(X-μ)²]" survives OCR as this.
    if symbols >= 1 and _ASSIGNMENT.match(stripped) and len(stripped.split()) <= 20:
        return True
    return False


def contains_math(text: str) -> bool:
    """Whether a block of text carries any mathematical notation worth preserving."""
    return any(is_math_line(line) for line in text.splitlines())


def find_math_spans(text: str) -> list[MathSpan]:
    """Character spans of explicitly-delimited math ($$…$$, \\[…\\], \\begin{equation}…, …).

    Only *delimited* math is reported — a span is a promise that the enclosed characters are
    verbatim-significant, and only delimiters give us reliable boundaries. Line-level heuristics
    (`is_math_line`) handle undelimited notation, which is chunking's concern, not masking's.
    Overlapping matches are resolved longest-first, so `$$…$$` beats the `$…$` inside it.
    """
    spans: list[MathSpan] = []
    for pattern in _DELIMITED_MATH_PATTERNS:
        for match in pattern.finditer(text):
            candidate = MathSpan(match.start(), match.end())
            if not any(candidate.overlaps(existing) for existing in spans):
                spans.append(candidate)
    spans.sort(key=lambda span: span.start)
    return spans


_MASK_TEMPLATE = "\x00MATH{index}\x00"
_MASK_PATTERN = re.compile(r"\x00MATH(\d+)\x00")


def mask_math(text: str) -> tuple[str, list[str]]:
    """Replaces delimited math with opaque placeholders so text-normalizing regexes can't touch it.

    The placeholder uses NUL, which cannot occur in extracted document text, and contains no
    whitespace, hyphens, or digits-on-their-own-line — precisely the shapes `cleaning.py`'s
    regexes rewrite. Returns the masked text and the originals, positionally indexed.
    """
    spans = find_math_spans(text)
    if not spans:
        return text, []

    originals: list[str] = []
    pieces: list[str] = []
    cursor = 0
    for span in spans:
        pieces.append(text[cursor : span.start])
        pieces.append(_MASK_TEMPLATE.format(index=len(originals)))
        originals.append(text[span.start : span.end])
        cursor = span.end
    pieces.append(text[cursor:])
    return "".join(pieces), originals


def unmask_math(text: str, originals: list[str]) -> str:
    """Inverse of `mask_math`. Unknown indices are left as-is rather than raising: a mangled
    placeholder should degrade to visible junk in one chunk, never abort a whole ingestion."""
    if not originals:
        return text

    def restore(match: re.Match[str]) -> str:
        index = int(match.group(1))
        return originals[index] if index < len(originals) else match.group(0)

    return _MASK_PATTERN.sub(restore, text)
