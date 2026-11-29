"""Deterministic text matching shared by the eval generator (verbatim checks) and the judge."""
from __future__ import annotations

import re

STOPW = set("a an the of to in on for and or is are was were be been it its this that with as at by from "
            "per each every".split())
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def norm(s: str) -> str:
    s = str(s).lower()
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s)          # 6,379.08 -> 6379.08
    s = re.sub(r"[^a-z0-9.%\s]", " ", s)
    s = re.sub(r"(?<![0-9])\.|\.(?![0-9])", " ", s)   # sentence dots, keep decimals
    return re.sub(r"\s+", " ", s).strip()


def numbers_in(text: str) -> list[float]:
    return [float(x) for x in _NUM.findall(norm(text))]


def words_in(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", norm(text)) if w not in STOPW]


def _is_number(s: str) -> float | None:
    t = re.sub(r"[\s$₹€£,]", "", str(s))
    return float(t) if re.fullmatch(r"-?\d+(?:\.\d+)?", t) else None


def num_close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.01, 0.001 * abs(b))


def contains_verbatim(needle: str, haystack: str) -> bool:
    n, h = norm(needle), norm(haystack)
    return bool(n) and re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", h) is not None


def fact_in_text(fact: str, text: str) -> bool:
    """Is `fact` stated in `text`? exact (normalised) match, numeric tolerance, or number+words match."""
    v = _is_number(fact)
    if v is not None:
        return any(num_close(x, v) for x in numbers_in(text))
    if contains_verbatim(fact, text):
        return True
    nums = numbers_in(fact)
    words = words_in(fact)
    have = set(words_in(text))
    if nums:                                         # numbers are decisive: a wrong number is a wrong fact
        if all(any(num_close(x, n) for x in numbers_in(text)) for n in nums):
            return not words or sum(w in have for w in words) / len(words) >= 0.5
        return False
    if len(words) >= 3:
        return sum(w in have for w in words) / len(words) >= 0.85
    return False


def jaccard(a: str, b: str) -> float:
    A, B = set(words_in(a)), set(words_in(b))
    return len(A & B) / len(A | B) if A | B else 0.0
