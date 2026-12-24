"""Linguistic lexicons used by the heuristic engine.

All term lists are merged from the original project files
(``ml_model.py``, ``fake_detector.py`` and ``text_processor.py``) so no
original indicator was dropped.  They are compiled with word boundaries so
that e.g. ``"ani"`` no longer matches inside "animal" and ``"who"`` no longer
matches inside "whoever" (a defect of the original substring matching).
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable, List, Pattern, Sequence

# --------------------------------------------------------------------------
# Strong sensational / conspiracy terms (weight 1.0)
# --------------------------------------------------------------------------
SENSATIONAL_STRONG: List[str] = [
    "shocking", "bombshell", "explosive", "unbelievable", "jaw-dropping",
    "mind-blowing", "outrageous", "scandalous", "exposed", "finally exposed",
    "cover-up", "coverup", "they don't want you to know", "they are hiding",
    "what they're not telling", "media blackout", "mainstream media won't",
    "censored", "suppressed", "wake up", "sheeple", "sheep", "illuminati",
    "deep state", "globalist", "plandemic", "scamdemic", "hoax", "conspiracy",
    "false flag", "staged", "crisis actor", "nwo", "new world order",
    "must share", "share before deleted", "going viral", "miracle",
    "miracle cure", "doctors hate", "big pharma", "government hiding",
    "unbelievable truth", "you won't believe", "truth about",
    "exclusive revelation", "whistleblower", "insider reveals",
    "terrifying", "stunning",
]

# Words that appear in legitimate reporting too -> counted at 40 % weight.
SENSATIONAL_WEAK: List[str] = [
    "secret", "leaked", "banned", "urgent", "alert", "warning", "breaking",
    "exclusive", "cure", "hidden", "fraud", "lie", "scandal",
]

EMOTIONAL: List[str] = [
    "angry", "furious", "enraged", "disgusting", "disgusted", "evil",
    "traitor", "patriot", "hero", "villain", "monster", "criminal", "corrupt",
    "liar", "hypocrite", "fraud", "cheat", "puppet", "slave", "sheep",
    "wake up", "fight back", "resist", "revolution", "uprising",
]

CREDIBILITY: List[str] = [
    "according to", "researchers", "study", "report", "officials", "confirmed",
    "stated", "announced", "published", "data shows", "evidence", "sources say",
    "spokesperson", "spokesperson said", "in a statement", "government",
    "ministry", "court", "police", "hospital", "university", "institute",
    "research", "research shows", "study finds", "officials said", "reported",
    "statistics", "peer-reviewed", "expert", "statement", "press conference",
    "scientists", "analysts", "survey", "poll",
]

TRUSTED_SOURCES: List[str] = [
    "bbc", "reuters", "ap news", "associated press", "ndtv", "the hindu",
    "times of india", "indian express", "mint", "economic times", "cnn",
    "new york times", "washington post", "guardian", "al jazeera", "nature",
    "science", "lancet", "who", "unicef", "world health organization", "pib",
    "press information bureau", "ani", "pti",
]

ABSOLUTIST: List[str] = [
    "never", "always", "every", "all", "nobody", "everyone", "totally",
    "completely", "absolutely", "definitely", "certainly", "obviously",
]

# Regex patterns.  ``cs`` = case sensitive.
CLICKBAIT_PATTERNS = [
    (r"\byou won'?t believe\b", False, "“you won't believe”"),
    (r"\bwhat happened next\b", False, "“what happened next”"),
    (r"\bthis is why\b", False, "“this is why”"),
    (r"\bthe truth about\b", False, "“the truth about”"),
    (r"\bthey don'?t want you\b", False, "“they don't want you…”"),
    (r"\bnumber \d+ will shock you\b", False, "“…will shock you”"),
    (r"\bbefore it'?s (?:deleted|taken down|removed)\b", False, "“before it's deleted”"),
    (r"\b(?:100%|proven|guaranteed|definitive)(?!\w)", False, "absolute certainty claims"),
    (r"(?<![A-Za-z])[A-Z]{4,}(?![A-Za-z])", True, "ALL-CAPS words"),   # BUG FIX: original ran this with IGNORECASE
    (r"!{2,}", False, "repeated exclamation marks"),
    (r"\?{2,}", False, "repeated question marks"),
]

KNOWN_FALSE_CLAIMS = [
    (r"\bcures? (?:cancer|covid|diabetes|hiv|aids)\b", "claims of a universal disease cure"),
    (r"\bcured (?:cancer|covid|diabetes|hiv|aids)\b", "claims of a universal disease cure"),
    (r"\bdoctors (?:hate|don'?t want)\b", "“doctors hate…” clickbait claim"),
    (r"\bgovernment (?:hiding|coverup|cover-up)\b", "“government hiding” claim"),
    (r"\baliens (?:exist|landed|confirmed)\b", "extraterrestrial claim"),
    (r"\b5g (?:causes|spread|spreads|kills)\b", "5G health-conspiracy claim"),
    (r"\bvaccines? (?:cause|causes) autism\b", "debunked vaccine claim"),
    (r"\bearth is flat\b", "flat-earth claim"),
    (r"\bmoon landing (?:fake|hoax|staged)\b", "moon-landing denial"),
    (r"\bchemtrails?\b", "chemtrail conspiracy"),
    (r"\bmind[- ]control\b", "mind-control conspiracy claim"),
]

CITATION_PATTERN = re.compile(
    r"\b(said|says|according to|reported|reports|source|sources|expert|experts|"
    r"stated|confirmed|announced|told|spokesperson|officials?)\b",
    re.IGNORECASE,
)

POSITIVE_WORDS = {
    "good", "great", "amazing", "excellent", "wonderful", "positive", "success",
    "achieve", "achieved", "win", "won", "benefit", "benefits", "improve",
    "improved", "growth", "progress", "safe", "agreement", "recovery", "gain",
}
NEGATIVE_WORDS = {
    "bad", "terrible", "awful", "horrible", "worst", "negative", "fail",
    "failed", "lose", "lost", "danger", "dangerous", "threat", "crisis",
    "attack", "death", "deaths", "killed", "war", "disaster", "collapse",
    "fear", "panic", "decline", "crash",
}

# --------------------------------------------------------------------------
# Compilation helpers
# --------------------------------------------------------------------------
def _norm(text: str) -> str:
    """Normalise typographic apostrophes/dashes so lexicon terms match."""
    return (
        text.replace("\u2019", "'").replace("\u2018", "'")
        .replace("\u201c", '"').replace("\u201d", '"')
        .replace("\u2013", "-").replace("\u2014", "-")
    )


def phrase_regex(phrase: str) -> Pattern[str]:
    """Compile a lexicon phrase to a word-boundary, case-insensitive regex."""
    p = re.escape(_norm(phrase.lower()))
    p = p.replace(r"\ ", r"\s+").replace(r"\-", r"[-\s]?")
    p = p.replace("'", "'?") if "'" in phrase else p
    return re.compile(rf"(?<![A-Za-z0-9]){p}(?![A-Za-z0-9])", re.IGNORECASE)


@lru_cache(maxsize=None)
def compiled(terms: Sequence[str]) -> List[tuple]:
    return [(t, phrase_regex(t)) for t in terms]


def find_terms(text: str, terms: Iterable[str]) -> List[str]:
    """Return the lexicon terms present in ``text`` (word-boundary matched)."""
    norm = _norm(text)
    hits = [t for t, rx in compiled(tuple(terms)) if rx.search(norm)]
    # Count overlapping matches once: drop "miracle" when "miracle cure" matched.
    return [t for t in hits if not any(t != o and t in o for o in hits)]
