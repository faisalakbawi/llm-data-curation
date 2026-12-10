"""Curation filters: exact dedup, near dedup, language, PII, quality."""

import hashlib
import re

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
CARD = re.compile(r"\b(?:\d[ -]?){13,16}\b")

EN_STOP = set("the of and to in is was for on with as by at an be this that".split())
IT_STOP = set("il lo la di e che un per con del della dei delle sono era".split())
AR_CHARS = re.compile(r"[\u0600-\u06FF]")


def exact_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.lower().split()).encode()).hexdigest()


def guess_language(text: str) -> str:
    """Crude heuristic language guess: Arabic by script, else stopword
    majority between English and Italian, default 'other' if neither wins.
    Honest: this is a demo filter, not a real langid model."""
    if AR_CHARS.search(text):
        return "ar"
    words = set(re.findall(r"[^\W\d_]+", text.lower()))
    en, it = len(words & EN_STOP), len(words & IT_STOP)
    if en == 0 and it == 0:
        return "other"
    return "en" if en >= it else "it"


def pii_hits(text: str) -> list[str]:
    hits = []
    if EMAIL.search(text):
        hits.append("email")
    if CARD.search(text):
        hits.append("card")
    return hits


def quality_issues(text: str, min_words: int = 15) -> list[str]:
    issues = []
    words = text.split()
    if len(words) < min_words:
        issues.append("too_short")
    alpha = sum(c.isalpha() for c in text)
    if len(text) and alpha / len(text) < 0.55:
        issues.append("low_alpha_ratio")
    lines = [l for l in text.split("\n") if l.strip()]
    if len(lines) >= 4 and len(set(lines)) / len(lines) < 0.6:
        issues.append("boilerplate_lines")
    return issues
