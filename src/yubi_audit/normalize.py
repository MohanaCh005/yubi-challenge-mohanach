"""Text normalisation: neutralises cheap evasion tricks before pattern matching.

Pipeline (order matters):
  1. Unicode NFKC           full-width / styled characters -> plain
  2. strip invisible chars  zero-width space, soft hyphen, ...
  3. native digits -> ASCII Devanagari / Telugu / Arabic-Indic digits -> 0-9
  4. casefold
  5. homoglyph folding      Cyrillic/Greek look-alikes -> Latin; curly quotes -> '
  6. collapse whitespace
  7. re-join spaced letters "p i n" -> "pin"
  8. spoken digits          "four one one one" -> "4111", "double five" -> "55"
"""
from __future__ import annotations

import re
import unicodedata

_INVISIBLE = {ord(c): None for c in "\u200b\u200c\u200d\u200e\u200f\u2060\ufeff\u00ad"}

# Look-alike letters -> Latin (written as escapes so the source stays unambiguous).
_FOLD = str.maketrans({
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c",
    "\u0445": "x", "\u0443": "y", "\u0456": "i", "\u0458": "j", "\u043a": "k",
    "\u0455": "s", "\u04bb": "h",                                   # Cyrillic
    "\u03bf": "o", "\u03b1": "a", "\u03bd": "v", "\u03c1": "p",
    "\u03b9": "i", "\u03ba": "k",                                   # Greek
    "\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u0060": "'",     # quotes
})

_DIGIT_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_REPEAT = {"double": 2, "triple": 3}
_UNIT = r"(?:(?:double|triple)[\s-]+)?(?:" + "|".join(_DIGIT_WORDS) + r")"
_SEP = r"[\s,\-]+"
_SPOKEN_RUN = re.compile(rf"\b{_UNIT}(?:{_SEP}{_UNIT})+\b")
_SPACED_LETTERS = re.compile(r"\b(?:[a-z] ){2,}[a-z]\b")
_DIGIT_RUN = re.compile(r"[0-9](?:[ \-]?[0-9])*")

MIN_SPOKEN_DIGITS = 3   # shorter runs ("one two") are left alone: too ambiguous


def _native_digits_to_ascii(text: str) -> str:
    return "".join(
        str(unicodedata.decimal(ch)) if unicodedata.category(ch) == "Nd" else ch
        for ch in text
    )


def _spoken_to_digits(m: re.Match) -> str:
    out, repeat = [], 1
    for tok in re.split(_SEP, m.group(0)):
        if tok in _REPEAT:
            repeat = _REPEAT[tok]
        else:
            out.append(_DIGIT_WORDS[tok] * repeat)
            repeat = 1
    digits = "".join(out)
    return digits if len(digits) >= MIN_SPOKEN_DIGITS else m.group(0)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_INVISIBLE)
    text = _native_digits_to_ascii(text).casefold().translate(_FOLD)
    text = re.sub(r"\s+", " ", text).strip()
    text = _SPACED_LETTERS.sub(lambda m: m.group(0).replace(" ", ""), text)
    return _SPOKEN_RUN.sub(_spoken_to_digits, text)


def find_digit_runs(text: str) -> list[tuple[int, int, str]]:
    """Digit sequences, tolerating single spaces/hyphens between digits.
    Returns (start, end, digits-only-string) for each run."""
    return [
        (m.start(), m.end(), re.sub(r"[ \-]", "", m.group(0)))
        for m in _DIGIT_RUN.finditer(text)
    ]