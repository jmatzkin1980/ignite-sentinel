"""Shared verbatim-quote grounding: is this quote literally in that text? (REL-053)

Agents propose cited items; the runtime checks the quote is in the source. This is the one
resolver for that decision. Accepted: an exact match, or a match after normalizing both sides
(NFKC, smart quotes and dashes, whitespace runs, case, accents). A near miss is reported as
`fuzzy` with a hint at the closest passage but is NEVER accepted: the quote must be copied.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache

HINT_CHARS = 120
_FUZZY_SHINGLE = 8
_FUZZY_MAX_SHINGLES = 24
_FUZZY_MAX_CANDIDATES = 200
_FUZZY_SCAN_LIMIT = 20000
_FUZZY_MAX_QUOTE = 400  # a longer normalized quote never reaches the fuzzy hint
_FUZZY_WORK_BUDGET = 60000  # total characters of windows compared per call

_PUNCTUATION = {
    **{ord(c): "'" for c in "‘’‚‛"},
    **{ord(c): '"' for c in "“”„‟«»"},
    **{ord(c): "-" for c in "–—‑‐‒−"},
}


@dataclass(frozen=True)
class Grounding:
    """The verdict on one quote. `ok` is True only for `exact` and `normalized`."""

    match: str  # exact | normalized | fuzzy | none
    ok: bool
    start: int = -1  # offsets in the ORIGINAL haystack (end exclusive)
    end: int = -1
    line: int = 0  # 1-based line of the original haystack where the match starts
    occurrences: int = 0
    hint: str = ""
    too_short: bool = False
    ratio: float = 0.0


def _fold_char(char: str) -> str:
    if char.isascii():  # fast path: only case and whitespace change
        return " " if char.isspace() else char.lower()
    out: list[str] = []
    for piece in unicodedata.normalize("NFKC", char):
        piece = piece.translate(_PUNCTUATION)
        if piece.isspace():
            out.append(" ")
            continue
        for sub in unicodedata.normalize("NFD", piece.casefold()):
            if not unicodedata.combining(sub):
                out.append(sub)
    return "".join(out)


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    """The normalized text and, per output character, its index in `text`."""
    chars: list[str] = []
    index: list[int] = []
    for position, original in enumerate(text):
        for piece in _fold_char(original):
            if piece == " " and (not chars or chars[-1] == " "):
                continue
            chars.append(piece)
            index.append(position)
    while chars and chars[-1] == " ":
        chars.pop()
        index.pop()
    return "".join(chars), index


_cached_map = lru_cache(maxsize=8)(_normalize_with_map)


def normalize_for_grounding(text: str) -> str:
    """The comparison form: NFKC, ASCII quotes and dashes, one-space whitespace, casefold, no accents."""
    return _normalize_with_map(text)[0]


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _closest(norm: str, nq: str, threshold: float) -> tuple[int, int, float] | None:
    """The best (start, end, ratio) window of `norm` against `nq`, bounded in cost; None below threshold."""
    size = len(nq)
    if size == 0 or not norm or size > _FUZZY_MAX_QUOTE:
        return None
    starts: set[int] = set()
    step = max(_FUZZY_SHINGLE, size // _FUZZY_MAX_SHINGLES)
    for offset in range(0, max(1, size - _FUZZY_SHINGLE + 1), step):
        shingle = nq[offset : offset + _FUZZY_SHINGLE]
        position = norm.find(shingle)
        found = 0
        while position >= 0 and found < 8:
            starts.add(max(0, position - offset))
            found += 1
            position = norm.find(shingle, position + 1)
        if len(starts) >= _FUZZY_MAX_CANDIDATES:
            break
    if not starts and len(norm) <= _FUZZY_SCAN_LIMIT:
        starts = set(range(0, max(1, len(norm) - size + 1), max(1, size // 4)))
    best: tuple[int, int, float] | None = None
    spent = 0
    for start in sorted(starts)[:_FUZZY_MAX_CANDIDATES]:
        if spent >= _FUZZY_WORK_BUDGET:
            break
        spent += size
        window = norm[start : start + size + max(2, size // 10)]
        matcher = SequenceMatcher(None, nq, window, autojunk=False)
        if matcher.real_quick_ratio() < threshold or matcher.quick_ratio() < threshold:
            continue
        ratio = matcher.ratio()
        if best is None or ratio > best[2]:
            best = (start, start + len(window), ratio)
    if best is None or best[2] < threshold:
        return None
    return best


def resolve_quote(
    haystack: str, quote: str, *, min_chars: int = 0, fuzzy_hint_threshold: float = 0.85, fuzzy: bool = True
) -> Grounding:
    """Where `quote` sits in `haystack`: exact, normalized, fuzzy (rejected, with a hint) or none."""
    wanted = quote.strip() if isinstance(quote, str) else ""
    if not wanted:
        return Grounding("none", False)
    if len(wanted) < min_chars:
        return Grounding("none", False, too_short=True)
    count = haystack.count(wanted)
    if count:
        start = haystack.find(wanted)
        return Grounding("exact", True, start, start + len(wanted), _line_of(haystack, start), count)
    norm, index = _cached_map(haystack)
    nq = normalize_for_grounding(wanted)
    if nq:
        count = norm.count(nq)
        if count:
            at = norm.find(nq)
            start, end = index[at], index[at + len(nq) - 1] + 1
            return Grounding("normalized", True, start, end, _line_of(haystack, start), count)
    found = _closest(norm, nq, fuzzy_hint_threshold) if nq and fuzzy else None
    if found is None:
        return Grounding("none", False)
    a, b, ratio = found
    b = min(b, len(index))
    start, end = index[a], index[b - 1] + 1
    passage = " ".join(haystack[start:end].split())
    if len(passage) > HINT_CHARS:
        passage = passage[: HINT_CHARS - 3] + "..."
    hint = f'closest passage: "{passage}" (a near match is rejected: copy the quote verbatim)'
    return Grounding("fuzzy", False, start, end, _line_of(haystack, start), 0, hint, False, ratio)
