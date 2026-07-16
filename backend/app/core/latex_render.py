"""Lightweight LaTeX → Unicode rendering for displays that can't typeset (CORRECT.md Task 2).

The Wear OS watch has no math typesetting engine, and shipping KaTeX/MathJax in a WebView onto a
watch is exactly the "heavy dependency" the sprint says to avoid. But the previous behaviour —
dumping raw LaTeX (`\\hat\\theta = (X^TX)^{-1}X^Ty`) into a monospace label — made mathematical
content unreadable, which for a system whose whole point is teaching mathematics is a serious
usability defect, not a cosmetic one.

The root cause was never the pipeline: LaTeX is preserved correctly end to end. It was that nothing
ever converted it into something a plain text label can show. This module is that conversion — a
best-effort transform to Unicode (superscripts, subscripts, Greek, operators, fractions, accents)
that stays a pure, dependency-free string function. It is memoized, so a given expression is only
ever rendered once.

It is deliberately *best effort*: notation it can't map degrades to a clean readable form (e.g.
`x^{(k)}` → `x^(k)`) rather than staying raw or throwing. It is not a typesetter and does not aim
to be one.
"""

import re
from functools import lru_cache

# Symbol commands → Unicode. Longest names first matters at substitution time (see _SYMBOL_RE).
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
    "pm": "±", "mp": "∓", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠",
    "ne": "≠", "approx": "≈", "equiv": "≡", "cong": "≅", "sim": "∼", "propto": "∝",
    "in": "∈", "notin": "∉", "ni": "∋", "subset": "⊂", "subseteq": "⊆", "supset": "⊃",
    "supseteq": "⊇", "cup": "∪", "cap": "∩", "emptyset": "∅", "varnothing": "∅",
    "forall": "∀", "exists": "∃", "neg": "¬", "land": "∧", "lor": "∨", "oplus": "⊕",
    "otimes": "⊗", "perp": "⊥", "parallel": "∥", "angle": "∠", "sqrt": "√",
    "rightarrow": "→", "to": "→", "leftarrow": "←", "leftrightarrow": "↔", "mapsto": "↦",
    "Rightarrow": "⇒", "Leftarrow": "⇐", "Leftrightarrow": "⇔", "implies": "⇒", "iff": "⇔",
    "therefore": "∴", "because": "∵", "ldots": "…", "cdots": "⋯", "dots": "…", "vdots": "⋮",
    "prime": "′", "circ": "∘", "bullet": "•", "star": "⋆", "dagger": "†", "hbar": "ℏ",
    "ell": "ℓ", "Re": "ℜ", "Im": "ℑ", "aleph": "ℵ", "nabla ": "∇",
    "langle": "⟨", "rangle": "⟩", "lceil": "⌈", "rceil": "⌉", "lfloor": "⌊", "rfloor": "⌋",
    "gg": "≫", "ll": "≪", "mid": "∣", "vert": "|", "lvert": "|", "rvert": "|", "Vert": "‖",
    "setminus": "∖", "wedge": "∧", "vee": "∨", "log": "log", "ln": "ln", "exp": "exp",
    "sin": "sin", "cos": "cos", "tan": "tan", "det": "det", "max": "max", "min": "min",
    "arg": "arg", "lim": "lim", "sup": "sup", "inf": "inf",
}

# Blackboard-bold sets: \mathbb{R} → ℝ.
_MATHBB = {"R": "ℝ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "C": "ℂ", "P": "ℙ", "E": "𝔼", "H": "ℍ"}

# Superscript / subscript glyph tables. Absent characters force the parenthesised fallback.
_SUPERSCRIPT = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸",
    "9": "⁹", "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾", "n": "ⁿ", "i": "ⁱ",
    "a": "ᵃ", "b": "ᵇ", "c": "ᶜ", "d": "ᵈ", "e": "ᵉ", "f": "ᶠ", "g": "ᵍ", "h": "ʰ", "j": "ʲ",
    "k": "ᵏ", "l": "ˡ", "m": "ᵐ", "o": "ᵒ", "p": "ᵖ", "r": "ʳ", "s": "ˢ", "t": "ᵗ", "u": "ᵘ",
    "v": "ᵛ", "w": "ʷ", "x": "ˣ", "y": "ʸ", "z": "ᶻ", "T": "ᵀ",
}
_SUBSCRIPT = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆", "7": "₇", "8": "₈",
    "9": "₉", "+": "₊", "-": "₋", "=": "₌", "(": "₍", ")": "₎", "a": "ₐ", "e": "ₑ", "i": "ᵢ",
    "j": "ⱼ", "o": "ₒ", "r": "ᵣ", "u": "ᵤ", "v": "ᵥ", "x": "ₓ", "n": "ₙ", "m": "ₘ", "t": "ₜ",
    "k": "ₖ", "l": "ₗ", "p": "ₚ", "s": "ₛ", "h": "ₕ",
}

# Combining accents: \hat{x} → x̂. The mark is appended after the (single) base character.
_ACCENTS = {"hat": "̂", "bar": "̅", "vec": "⃗", "tilde": "̃", "dot": "̇", "ddot": "̈"}

_SYMBOL_RE = re.compile(r"\\([A-Za-z]+)")
_BRACE_GROUP = r"\{([^{}]*)\}"


def _map_run(text: str, table: dict[str, str]) -> str | None:
    """Every char maps in `table` → the mapped run; otherwise None (caller uses the fallback)."""
    out = []
    for char in text:
        mapped = table.get(char)
        if mapped is None:
            return None
        out.append(mapped)
    return "".join(out)


def _apply_scripts(text: str) -> str:
    """Resolve ^ and _ (super/subscripts). Braced groups are resolved recursively first so that
    nested notation like `x^{a_1}` degrades sensibly. Single-token forms `x^2` / `x_i` are handled
    too. Unmappable content falls back to `^(...)` / `_(...)`, which stays readable."""

    # Braced groups: x^{...}, x_{...}
    def repl_braced(match: re.Match[str]) -> str:
        marker, inner = match.group(1), _apply_scripts(match.group(2))
        table = _SUPERSCRIPT if marker == "^" else _SUBSCRIPT
        mapped = _map_run(inner, table)
        if mapped is not None:
            return mapped
        return f"{marker}({inner})" if len(inner) > 1 or inner == "" else f"{marker}{inner}"

    text = re.sub(r"([\^_])" + _BRACE_GROUP, repl_braced, text)

    # Single-token: x^2, x_i, a^T
    def repl_single(match: re.Match[str]) -> str:
        marker, token = match.group(1), match.group(2)
        table = _SUPERSCRIPT if marker == "^" else _SUBSCRIPT
        return table.get(token, f"{marker}{token}")

    text = re.sub(r"([\^_])([A-Za-z0-9+\-=])", repl_single, text)
    return text


def _apply_fractions(text: str) -> str:
    r"""\frac{a}{b} → a/b, parenthesising multi-character numerator/denominator for clarity."""

    def wrap(part: str) -> str:
        part = part.strip()
        return part if len(part) <= 1 else f"({part})"

    pattern = re.compile(r"\\(?:frac|tfrac|dfrac)\s*" + _BRACE_GROUP + r"\s*" + _BRACE_GROUP)
    prev = None
    while prev != text:  # repeat for nested fractions
        prev = text
        text = pattern.sub(lambda m: f"{wrap(m.group(1))}/{wrap(m.group(2))}", text)
    return text


def _apply_symbols(text: str) -> str:
    """Substitute every \\name that is a known symbol (\\alpha → α); keep unknown command names as
    plain text (\\argmax → argmax) rather than leaving a stray backslash."""

    def sub(match: re.Match[str]) -> str:
        name = match.group(1)
        return _SYMBOLS.get(name, name)

    return _SYMBOL_RE.sub(sub, text)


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
    text = re.sub(r"\\(?:mathrm|mathbf|mathcal|mathsf|mathtt|mathit|text|operatorname|boldsymbol)\s*" + _BRACE_GROUP, r"\1", text)
    # Row break in matrices/aligns → space. MUST come before the spacing-command rule below, or
    # that rule eats the second backslash of `\\ ` and leaves the first stranded.
    text = text.replace(r"\\", " ")
    # Spacing / sizing commands become a space or nothing.
    text = re.sub(r"\\(?:left|right|big|Big|bigg|Bigg|displaystyle|limits)\b", "", text)
    text = re.sub(r"\\[,;:!> ]", " ", text)
    return text


# Inline math spans embedded in prose: $…$, $$…$$, \(…\), \[…\]. The Teacher Agent sometimes puts
# notation in a block's prose `content` rather than its dedicated `latex` field, so prose needs
# rendering too or that notation reaches the watch as raw LaTeX — the exact defect Task 2 targets.
_INLINE_MATH_RE = re.compile(
    r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]",
    re.DOTALL,
)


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

    text = _strip_formatting(text)
    text = _apply_accents(text)
    text = _apply_fractions(text)

    # Symbols: \alpha → α. The regex captures the full [A-Za-z]+ run, so \subseteq is looked up
    # whole, never mistaken for \subset + "eq".
    text = _apply_symbols(text)

    text = _apply_scripts(text)

    # Tidy leftover braces and collapse whitespace.
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    return text
