"""Text preprocessing and linguistic analysis (port of the original
``text_processor.py`` with bug fixes).

Fixes over the original:
* sentiment words are matched after stripping punctuation (``"success,"`` used
  to be missed) and case-folded;
* sensational-keyword matching uses word boundaries (``"lie"`` no longer fires
  inside "believe");
* readability also exposes the numeric Flesch score;
* citation detection is word-bounded and reported separately.
"""
from __future__ import annotations

import re
from typing import Dict, List

from core import lexicons as lx

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’\-]*")
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "have",
    "has", "had", "do", "does", "did", "will", "would", "could", "should", "may",
    "might", "shall", "can", "need", "to", "of", "in", "for", "on", "with", "at",
    "by", "from", "up", "about", "into", "through", "during", "before", "after",
    "above", "below", "and", "but", "or", "so", "yet", "both", "either",
    "neither", "not", "that", "this", "these", "those", "it", "its", "itself",
    "they",
}


def clean_text(text: str) -> str:
    """Normalise whitespace and strip control characters."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text or "")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def tokenize(text: str) -> List[str]:
    """Lower-cased content words without stop-words (original preprocessing)."""
    return [
        w for w in (m.group(0).lower() for m in _WORD_RE.finditer(text))
        if w not in _STOPWORDS and len(w) > 2
    ]


def split_sentences(text: str) -> List[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]


def count_syllables(word: str) -> int:
    word = word.lower()
    count, prev = 0, False
    for ch in word:
        is_v = ch in "aeiouy"
        if is_v and not prev:
            count += 1
        prev = is_v
    if word.endswith("e") and count > 1:
        count -= 1
    return max(1, count)


class TextProcessor:
    """Sentiment, sensationalism, readability, citations and red flags."""

    def analyze(self, text: str) -> Dict:
        text = clean_text(text)
        raw_words = text.split()
        word_count = len(raw_words)
        words = [w.strip(".,;:!?\"'()[]{}“”‘’").lower() for w in raw_words]
        sentences = split_sentences(text)
        n_sent = max(len(sentences), 1)
        avg_sentence_len = word_count / n_sent

        # ── sentiment (lexicon based) ────────────────────────────────
        pos = sum(1 for w in words if w in lx.POSITIVE_WORDS)
        neg = sum(1 for w in words if w in lx.NEGATIVE_WORDS)
        if neg > pos * 1.5:
            sentiment = "Negative"
        elif pos > neg * 1.5:
            sentiment = "Positive"
        else:
            sentiment = "Neutral"

        # ── sensationalism (same formula as the original) ────────────
        strong = lx.find_terms(text, lx.SENSATIONAL_STRONG)
        weak = lx.find_terms(text, lx.SENSATIONAL_WEAK)
        sens_hits = len(strong) + len(weak)
        caps_words = sum(
            1 for w in raw_words
            if len(w.strip(".,;:!?\"'()")) > 2 and w.strip(".,;:!?\"'()").isupper()
            and w.strip(".,;:!?\"'()").isalpha()
        )
        exclamations = text.count("!")
        sensationalism_score = min(
            100, round(len(strong) * 8 + len(weak) * 3.2 + caps_words * 3 + exclamations * 5)
        )

        # ── readability: Flesch Reading Ease ─────────────────────────
        flesch = None
        readability = "Unknown"
        if word_count > 0:
            syllables = sum(count_syllables(w) for w in words if w) or word_count
            flesch = 206.835 - 1.015 * (word_count / n_sent) - 84.6 * (syllables / word_count)
            flesch = round(max(0.0, min(100.0, flesch)), 1)
            readability = "Easy" if flesch > 70 else "Moderate" if flesch > 50 else "Complex"

        # ── citations ────────────────────────────────────────────────
        citations = CITATION_PATTERN_FINDALL(text)
        has_citations = bool(citations)

        # ── red flags ────────────────────────────────────────────────
        red_flags: List[str] = []
        if sens_hits >= 2 and (len(strong) >= 1):
            shown = ", ".join((strong + weak)[:4])
            red_flags.append(f"{sens_hits} sensational keywords ({shown})")
        if caps_words > 3:
            red_flags.append(f"{caps_words} ALL CAPS words")
        if exclamations > 2:
            red_flags.append(f"{exclamations} exclamation marks")
        if word_count >= 8 and avg_sentence_len < 5:
            red_flags.append("Very short sentences (clickbait style)")
        if not has_citations:
            red_flags.append("No source citations detected")
        absolutist = lx.find_terms(text, lx.ABSOLUTIST)
        if len(absolutist) >= 3:
            red_flags.append(f"Absolutist language ({', '.join(absolutist[:4])})")
        emotional = lx.find_terms(text, lx.EMOTIONAL)
        if len(emotional) >= 2:
            red_flags.append(f"Emotionally charged wording ({', '.join(emotional[:3])})")

        return {
            "sentiment": sentiment,
            "sensationalism_score": int(sensationalism_score),
            "word_count": word_count,
            "readability": readability,
            "flesch_score": flesch,
            "sentence_count": len(sentences),
            "avg_sentence_length": round(avg_sentence_len, 1),
            "caps_words": caps_words,
            "exclamations": exclamations,
            "has_citations": has_citations,
            "citation_terms": sorted({c.lower() for c in citations})[:6],
            "positive_terms": pos,
            "negative_terms": neg,
            "red_flags": red_flags,
        }


def CITATION_PATTERN_FINDALL(text: str) -> List[str]:
    return [m if isinstance(m, str) else m[0] for m in lx.CITATION_PATTERN.findall(text)]
