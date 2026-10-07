"""Lightweight LaTeX → Unicode rendering for displays that can't typeset (CORRECT.md Task 2).

The Wear OS watch has no math typesetting engine, and shipping KaTeX/MathJax in a WebView onto a
watch is exactly the "heavy dependency" the sprint says to avoid. But dumping raw LaTeX
(`\\hat\\theta = (X^TX)^{-1}X^Ty`) into a text label made mathematical content unreadable, which
for a system whose whole point is teaching mathematics is a serious usability defect.

This module is the conversion layer — a best-effort transform to Unicode (superscripts,
subscripts, Greek, operators, fractions, roots, accents) that stays a pure, dependency-free,
memoized string function. Three functions:

* `render_latex`   — a string that IS a formula (the `latex` field).
* `render_inline_math` — prose whose *delimited* spans (`$…$`, `\\(...\\)`) are formulas.
* `render_prose`   — prose as the LLM actually writes it: markdown emphasis, bullet dashes,
  and — critically — **undelimited** LaTeX fragments (`\\sigma^2` bare in a sentence), which
  models emit constantly no matter what the prompt says. This was the main leak: only delimited
  spans were rendered, so bare commands reached the watch raw.

Output is constrained to a **watch-safe** glyph repertoire: Basic Multilingual Plane only, no
Plane-1 math alphanumerics (𝔼 → E — supplementary-plane glyphs are tofu boxes on most watch
fonts), ASCII angle brackets instead of U+27E8/27E9 (spotty coverage). Best effort by design:
what can't map degrades to a readable form (`x^{AB}` → `x^(AB)`), never to raw LaTeX.
"""

import re
from functools import lru_cache

# Symbol commands → Unicode (BMP only — see module docstring).
_SYMBOLS = {
    # Greek lowercase
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "ϑ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "varpi": "ϖ", "rho": "ρ",
    "varrho": "ϱ", "sigma": "σ", "varsigma": "ς", "tau": "τ", "upsilon": "υ", "phi": "φ",
    "varphi": "ϕ", "chi": "χ", "psi": "ψ", "omega": "ω",
    # Greek uppercase
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π",
    "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    # Operators / relations
    "sum": "∑", "prod": "∏", "int": "∫", "iint": "∬", "oint": "∮", "partial": "∂",
    "nabla": "∇", "infty": "∞", "times": "×", "div": "÷", "cdot": "·", "ast": "∗",
    "pm": "±", "mp": "∓", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "leqslant": "≤",
    "geqslant": "≥", "neq": "≠", "ne": "≠", "approx": "≈", "equiv": "≡", "cong": "≅",
    "sim": "∼", "simeq": "≃", "propto": "∝", "asymp": "≍",
    "in": "∈", "notin": "∉", "ni": "∋", "subset": "⊂", "subseteq": "⊆", "supset": "⊃",
    "supseteq": "⊇", "cup": "∪", "cap": "∩", "emptyset": "∅", "varnothing": "∅",
    "forall": "∀", "exists": "∃", "neg": "¬", "lnot": "¬", "land": "∧", "lor": "∨",
    "wedge": "∧", "vee": "∨", "oplus": "⊕", "otimes": "⊗", "odot": "⊙",
    "perp": "⊥", "parallel": "∥", "angle": "∠",
    "rightarrow": "→", "to": "→", "leftarrow": "←", "leftrightarrow": "↔", "mapsto": "↦",
    "Rightarrow": "⇒", "Leftarrow": "⇐", "Leftrightarrow": "⇔", "implies": "⇒", "iff": "⇔",
    "uparrow": "↑", "downarrow": "↓",
    "therefore": "∴", "because": "∵", "ldots": "…", "cdots": "⋯", "dots": "…", "vdots": "⋮",
    "prime": "′", "circ": "∘", "degree": "°", "deg": "°", "bullet": "•", "star": "⋆",
    "dagger": "†", "hbar": "ℏ", "ell": "ℓ", "Re": "ℜ", "Im": "ℑ", "aleph": "ℵ",
    # Angle brackets deliberately ASCII: U+27E8/27E9 are missing from many watch fonts.
    "langle": "<", "rangle": ">",
    "lceil": "⌈", "rceil": "⌉", "lfloor": "⌊", "rfloor": "⌋",
    "gg": "≫", "ll": "≪", "mid": "∣", "vert": "|", "lvert": "|", "rvert": "|", "Vert": "‖",
    "setminus": "∖", "sqrt": "√",
    # Named operators keep their names — they ARE text.
    "log": "log", "ln": "ln", "exp": "exp", "sin": "sin", "cos": "cos", "tan": "tan",
    "det": "det", "max": "max", "min": "min", "arg": "arg", "lim": "lim", "sup": "sup",
    "inf": "inf", "Pr": "P", "Var": "Var", "Cov": "Cov", "bmod": "mod",
}

# Blackboard-bold sets. BMP letterlike symbols only — 𝔼 (U+1D53C) is Plane 1 and renders as a
# tofu box on most watch fonts, so expectation falls back to a plain E, which is how it's
# handwritten anyway.
_MATHBB = {"R": "ℝ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "C": "ℂ", "P": "ℙ", "H": "ℍ", "E": "E"}

# Superscript / subscript glyph tables. Absent characters force the parenthesised fallback.
_SUPERSCRIPT = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸",
    "9": "⁹", "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾", "n": "ⁿ", "i": "ⁱ",
    "a": "ᵃ", "b": "ᵇ", "c": "ᶜ", "d": "ᵈ", "e": "ᵉ", "f": "ᶠ", "g": "ᵍ", "h": "ʰ", "j": "ʲ",
    "k": "ᵏ", "l": "ˡ", "m": "ᵐ", "o": "ᵒ", "p": "ᵖ", "r": "ʳ", "s": "ˢ", "t": "ᵗ", "u": "ᵘ",
    "v": "ᵛ", "w": "ʷ", "x": "ˣ", "y": "ʸ", "z": "ᶻ", "T": "ᵀ", "*": "*",
}
_SUBSCRIPT = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆", "7": "₇", "8": "₈",
    "9": "₉", "+": "₊", "-": "₋", "=": "₌", "(": "₍", ")": "₎", "a": "ₐ", "e": "ₑ", "i": "ᵢ",
    "j": "ⱼ", "o": "ₒ", "r": "ᵣ", "u": "ᵤ", "v": "ᵥ", "x": "ₓ", "n": "ₙ", "m": "ₘ", "t": "ₜ",
    "k": "ₖ", "l": "ₗ", "p": "ₚ", "s": "ₛ", "h": "ₕ",
}

# Combining accents: \hat{x} → x̂. U+0304 macron for bar (wider font support than U+0305).
_ACCENTS = {"hat": "̂", "bar": "̄", "vec": "⃗", "tilde": "̃", "dot": "̇", "ddot": "̈", "overline": "̄"}

_SYMBOL_RE = re.compile(r"\\([A-Za-z]+)")
_BRACE_GROUP = r"\{([^{}]*)\}"

# ^\top / ^{\top} / ^\intercal — the transpose. Must resolve BEFORE the symbol pass, or "top"
# gets script-mapped letter by letter into the nonsense "ᵗᵒᵖ".
_TRANSPOSE_RE = re.compile(r"\^\s*(?:\{\s*\\(?:top|intercal)\s*\}|\\(?:top|intercal)\b)")

# Plane-1 or otherwise watch-risky glyphs that may still arrive embedded in model output.
_WATCH_SAFE = {"𝔼": "E", "⟨": "<", "⟩": ">"}


def _scrub_watch_safe(text: str) -> str:
    for risky, safe in _WATCH_SAFE.items():
        text = text.replace(risky, safe)
    return text


def _map_run(text: str, table: dict[str, str]) -> str | None:
    """Every char maps in `table` → the mapped run; otherwise None (caller uses the fallback)."""
    out = []
    for char in text:
        mapped = table.get(char)
        if mapped is None:
            return None
        out.append(mapped)
    return "".join(out)


def _apply_symbols(text: str) -> str:
    """Substitute every \\name that is a known symbol (\\alpha → α); keep unknown command names as
    plain text (\\argmax → argmax) rather than leaving a stray backslash."""

    def sub(match: re.Match[str]) -> str:
        name = match.group(1)
        return _SYMBOLS.get(name, name)

    return _SYMBOL_RE.sub(sub, text)


def _apply_scripts(text: str) -> str:
    """Resolve ^ and _ (super/subscripts). Braced groups are resolved recursively first so that
    nested notation like `x^{a_1}` degrades sensibly. Single-token forms `x^2` / `x_i` are handled
    too. Unmappable content falls back to `^(...)` / `_(...)`, which stays readable."""

    def repl_braced(match: re.Match[str]) -> str:
        marker, inner = match.group(1), _apply_scripts(match.group(2))
        table = _SUPERSCRIPT if marker == "^" else _SUBSCRIPT
        mapped = _map_run(inner, table)
        if mapped is not None:
            return mapped
        return f"{marker}({inner})" if len(inner) > 1 or inner == "" else f"{marker}{inner}"

    text = re.sub(r"([\^_])" + _BRACE_GROUP, repl_braced, text)

    def repl_single(match: re.Match[str]) -> str:
        marker, token = match.group(1), match.group(2)
        table = _SUPERSCRIPT if marker == "^" else _SUBSCRIPT
        return table.get(token, f"{marker}{token}")

    text = re.sub(r"([\^_])([A-Za-z0-9+\-=])", repl_single, text)
    return text


# One fraction argument: a brace group with no braces inside, or a single token (\frac12, \frac1{x}).
_FRAC_ARG = r"(?:\{([^{}]*)\}|([A-Za-z0-9]))"


def _is_atom(part: str) -> bool:
    """True when `part` already reads as one unit — a single character, or one bracketed group,
    optionally under a radical: x, √2, (a+b), √(2πσ²). Such a part needs no extra parentheses."""
    body = part[1:] if part.startswith("√") else part
    if len(body) <= 1:
        return True
    if not (body.startswith("(") and body.endswith(")")):
        return False
    depth = 0
    for i, ch in enumerate(body):
        depth += (ch == "(") - (ch == ")")
        if depth == 0 and i < len(body) - 1:
            return False  # "(a)(b)" closes before the end: two groups, not one
    return True


def _apply_fractions(text: str) -> str:
    r"""\frac{a}{b} → a/b, parenthesising multi-character numerator/denominator for clarity."""

    def wrap(part: str) -> str:
        part = part.strip()
        return part if _is_atom(part) else f"({part})"

    def repl(m: re.Match[str]) -> str:
        num = m.group(1) if m.group(1) is not None else m.group(2)
        den = m.group(3) if m.group(3) is not None else m.group(4)
        return f"{wrap(num)}/{wrap(den)}"

    pattern = re.compile(r"\\(?:frac|tfrac|dfrac)\s*" + _FRAC_ARG + r"\s*" + _FRAC_ARG)
    prev = None
    while prev != text:  # repeat for nested fractions
        prev = text
        text = pattern.sub(repl, text)
    return text


def _apply_sqrt(text: str) -> str:
    r"""\sqrt{2\pi\sigma^2} → √(2πσ²) — parenthesised, so the radical's scope stays unambiguous.
    A single-character argument keeps the tight form: \sqrt{2} → √2."""

    def repl(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        return f"√({inner})" if len(inner) > 1 else f"√{inner}"

    pattern = re.compile(r"\\sqrt\s*" + _BRACE_GROUP)
    prev = None
    while prev != text:  # nested radicals resolve inside-out
        prev = text
        text = pattern.sub(repl, text)
    return text


def _apply_fractions_and_roots(text: str) -> str:
    r"""Fractions and radicals, resolved together from the inside out.

    Each pattern only matches a brace group with no braces inside it, so `\frac{1}{\sqrt{2\pi}}`
    can't match as a fraction until the radical inside it has been resolved — and run one after the
    other, whichever came second was simply missed. The leftover was then stripped of its backslash
    and braces and reached the watch as `frac1√(2π)`. Alternating until nothing changes resolves any
    nesting of the two, in either direction.
    """
    prev = None
    while prev != text:
        prev = text
        text = _apply_fractions(_apply_sqrt(text))
    return text


def _apply_accents(text: str) -> str:
    for name, mark in _ACCENTS.items():
        # \hat{x} → x + combining mark. The group is symbol-substituted FIRST, so \hat{\theta}
        # accents θ, not the backslash of an unresolved \theta. Only the first char takes the mark.
        def braced(m: re.Match[str]) -> str:
            inner = _apply_symbols(m.group(1))
            return (inner[:1] + mark + inner[1:]) if inner else ""

        text = re.sub(r"\\" + name + r"\s*" + _BRACE_GROUP, braced, text)
        text = re.sub(r"\\" + name + r"\s+([A-Za-z0-9])", lambda m: m.group(1) + mark, text)
        text = re.sub(r"\\" + name + r"([A-Za-z])", lambda m: m.group(1) + mark, text)
    return text


def _strip_formatting(text: str) -> str:
    # \mathbb{R} → ℝ; other \mathX{...}/\text{...}/\operatorname{...} keep just the inner text.
    text = re.sub(r"\\mathbb\s*" + _BRACE_GROUP, lambda m: "".join(_MATHBB.get(c, c) for c in m.group(1)), text)
    text = re.sub(
        r"\\(?:mathrm|mathbf|mathcal|mathsf|mathtt|mathit|text|textrm|textit|textbf|operatorname\*?|boldsymbol|bm)\s*"
        + _BRACE_GROUP,
        r"\1",
        text,
    )
    # Row break in matrices/aligns → space. MUST come before the spacing-command rule below, or
    # that rule eats the second backslash of `\\ ` and leaves the first stranded.
    text = text.replace(r"\\", " ")
    # Spacing / sizing commands become a space or nothing.
    text = re.sub(r"\\(?:left|right|big|Big|bigg|Bigg|displaystyle|limits|nolimits)\b\.?", "", text)
    text = re.sub(r"\\[,;:!> ]", " ", text)
    text = text.replace(r"\|", "‖")
    return text


@lru_cache(maxsize=2048)
def render_latex(latex: str) -> str:
    """Best-effort LaTeX → Unicode for plain-text display. Pure and memoized: the same expression
    renders once and is reused. Never raises — unmappable notation degrades to a readable form."""
    if not latex:
        return ""

    text = latex.strip()
    # Strip surrounding math delimiters ($…$, $$…$$, \(…\), \[…\]) — the watch shows one block,
    # the delimiters are noise.
    text = re.sub(r"^\$\$?|\$\$?$", "", text).strip()
    text = re.sub(r"^\\[\(\[]|\\[\)\]]$", "", text).strip()
    # Matrix/aligned environments: drop the wrapper, keep the contents (rows already become spaces
    # via \\ handling). Column separators & → space.
    text = re.sub(r"\\begin\{[a-zA-Z*]+\}|\\end\{[a-zA-Z*]+\}", " ", text)
    text = text.replace("&", " ")

    text = _TRANSPOSE_RE.sub("ᵀ", text)  # before symbols, or "top" becomes a fake exponent
    text = _strip_formatting(text)
    text = _apply_accents(text)
    text = _apply_fractions_and_roots(text)

    # Symbols: \alpha → α. The regex captures the full [A-Za-z]+ run, so \subseteq is looked up
    # whole, never mistaken for \subset + "eq".
    text = _apply_symbols(text)

    text = _apply_scripts(text)

    # Tidy leftover braces, enforce the watch-safe repertoire, collapse whitespace.
    text = text.replace("{", "").replace("}", "")
    text = _scrub_watch_safe(text)
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    return text


# Inline math spans embedded in prose: $…$, $$…$$, \(…\), \[…\].
_INLINE_MATH_RE = re.compile(
    r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]",
    re.DOTALL,
)

# --- Markdown artifacts the LLM emits despite instructions. The watch has no markdown renderer,
# so literal ** and ` reach the student as noise unless stripped here. ---
_MD_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_MD_DUNDER = re.compile(r"__(.+?)__", re.DOTALL)
_MD_CODE = re.compile(r"`([^`\n]*)`")
_MD_BULLET = re.compile(r"(?m)^\s*[-*]\s+")

# --- Script forms that are safe to resolve in ordinary prose. `^` is essentially always math in
# educational text, so it converts freely. `_` is NOT: snake_case identifiers are real prose
# ("content_type"), so a bare `_x` only converts when it terminates a token (x_i, θ_1), which
# snake_case never does — the character after the subscript must not be another letter/digit. ---
_PROSE_SUP_BRACED = re.compile(r"\^" + _BRACE_GROUP)
_PROSE_SUP_SINGLE = re.compile(r"\^([A-Za-z0-9+\-])")
_PROSE_SUB_BRACED = re.compile(r"_" + _BRACE_GROUP)
_PROSE_SUB_SINGLE = re.compile(r"(?<=[A-Za-z0-9)\]])_([A-Za-z0-9])(?![A-Za-z0-9])")


@lru_cache(maxsize=2048)
def render_inline_math(text: str) -> str:
    """Render only the delimited math spans inside a prose string, leaving the prose untouched.
    A string with no math delimiters is returned unchanged, so this is safe to run on any content."""
    if not text or ("$" not in text and "\\(" not in text and "\\[" not in text):
        return text

    def repl(match: re.Match[str]) -> str:
        inner = next(g for g in match.groups() if g is not None)
        return render_latex(inner)

    return _INLINE_MATH_RE.sub(repl, text)


@lru_cache(maxsize=2048)
def render_prose(text: str) -> str:
    """Prose as the model actually writes it → prose as a watch can display it.

    Three cleanups, each targeting a real leak observed in live output:
    1. Markdown artifacts (**bold**, `code`, bullet dashes) — stripped/normalised.
    2. Delimited math spans — fully rendered (as before).
    3. **Undelimited** LaTeX — `\\sigma^2` or `(y_i - x_i^T \\theta)^2` bare in a sentence. Models
       emit these constantly regardless of prompt instructions, and they previously reached the
       watch raw. Every transform used here is backslash- or brace-anchored (plus the guarded
       script rules above), so ordinary prose — including snake_case — passes through untouched.
    """
    if not text:
        return text

    s = _MD_BOLD.sub(r"\1", text)
    s = _MD_DUNDER.sub(r"\1", s)
    s = _MD_CODE.sub(r"\1", s)
    s = _MD_BULLET.sub("• ", s)

    s = render_inline_math(s)

    if "\\" in s:  # undelimited LaTeX fragments
        s = _TRANSPOSE_RE.sub("ᵀ", s)
        s = _strip_formatting(s)
        s = _apply_accents(s)
        s = _apply_fractions_and_roots(s)
        s = _apply_symbols(s)
        # Any stray unpaired delimiters left behind by malformed model output.
        s = s.replace("\\(", "").replace("\\)", "").replace("\\[", "").replace("\\]", "")

    def sup_braced(m: re.Match[str]) -> str:
        inner = m.group(1)
        mapped = _map_run(inner, _SUPERSCRIPT)
        if mapped is not None:
            return mapped
        return f"^({inner})" if len(inner) > 1 else f"^{inner}"

    def sub_braced(m: re.Match[str]) -> str:
        inner = m.group(1)
        mapped = _map_run(inner, _SUBSCRIPT)
        if mapped is not None:
            return mapped
        return f"_({inner})" if len(inner) > 1 else f"_{inner}"

    s = _PROSE_SUP_BRACED.sub(sup_braced, s)
    s = _PROSE_SUP_SINGLE.sub(lambda m: _SUPERSCRIPT.get(m.group(1), f"^{m.group(1)}"), s)
    s = _PROSE_SUB_BRACED.sub(sub_braced, s)
    s = _PROSE_SUB_SINGLE.sub(lambda m: _SUBSCRIPT.get(m.group(1), f"_{m.group(1)}"), s)

    s = _scrub_watch_safe(s)
    return re.sub(r"[ \t]{2,}", " ", s).strip()
