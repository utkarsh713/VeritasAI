"""Unified fake-news detector.

Merges the two original engines:

* ``fake_detector.py``  – 3-verdict heuristic engine (FAKE / SUSPICIOUS / REAL)
  with signals and recommendations (was never wired into the Flask app);
* ``ml_model.py``       – the engine Flask actually used.  It added
  ``random.uniform`` noise to every prediction and hard-coded 94.7 % accuracy;
  both are removed.

Design rules
------------
* **Deterministic** – the same text always yields the same result.
* **Honest** – ``score_type`` is ``"heuristic"`` unless a real trained model is
  loaded (``"hybrid"``).  Heuristic scores are *risk indicators*, not
  calibrated probabilities.
* A REAL verdict never means "verified true".
"""
from __future__ import annotations

import re
from typing import Dict, List

from config.constants import DISCLAIMER, SHORT_TEXT_WORDS
from config.settings import get_settings
from core import lexicons as lx
from core.ml_engine import MLEngine
from core.text_processor import TextProcessor, clean_text
from core.topics import classify_topic

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN = re.compile(r"[A-Za-z]")
_OTHER_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)


def detect_language(text: str) -> str:
    """'en' (Latin script), 'hi' (Devanagari) or 'other' – script based, no external service."""
    dev, lat = len(_DEVANAGARI.findall(text)), len(_LATIN.findall(text))
    letters = len(_OTHER_LETTER.findall(text))
    if letters == 0 or lat / max(letters, 1) >= 0.7:
        return "en"
    return "hi" if dev >= lat and dev / max(letters, 1) >= 0.3 else "other"


LANGUAGE_WARNING = ("This text is mostly not in English. VeritasAI's language-pattern engine and its optional ML model were built for "
                    "English news, so this result is NOT reliable. Verify the claims with trusted sources.")

FAKE_THRESHOLD = 0.55
SUSPICIOUS_THRESHOLD = 0.30


class FakeNewsDetector:
    def __init__(self, ml: MLEngine | None = None, processor: TextProcessor | None = None):
        self.ml = ml or MLEngine()
        self.processor = processor or TextProcessor()

    # ------------------------------------------------------------------
    # Heuristic score
    # ------------------------------------------------------------------
    def _heuristic(self, text: str, nlp: Dict) -> Dict:
        signals: List[Dict] = []
        score = 0.0

        strong = lx.find_terms(text, lx.SENSATIONAL_STRONG)
        weak = lx.find_terms(text, lx.SENSATIONAL_WEAK)
        weighted = len(strong) + 0.4 * len(weak)
        if weighted:
            score += min(0.35, weighted * 0.07)
            signals.append({"type": "sensational", "items": (strong + weak)[:5], "weight": "high"})

        emotional = lx.find_terms(text, lx.EMOTIONAL)
        if emotional:
            score += min(0.20, len(emotional) * 0.04)
            signals.append({"type": "emotional", "items": emotional[:5], "weight": "medium"})

        clickbait_items: List[str] = []
        clickbait_hits = 0
        for pattern, case_sensitive, label in lx.CLICKBAIT_PATTERNS:
            if case_sensitive:      # ALL-CAPS handled separately below
                continue
            n = len(re.findall(pattern, text, re.IGNORECASE))
            if n:
                clickbait_hits += n
                clickbait_items.append(label)
        if clickbait_hits:
            score += min(0.25, clickbait_hits * 0.06)
            signals.append({"type": "clickbait", "items": clickbait_items[:4], "weight": "high"})

        known = [label for pat, label in lx.KNOWN_FALSE_CLAIMS if re.search(pat, text, re.IGNORECASE)]
        if known:
            score += 0.40
            signals.append({"type": "known_fake_claim", "items": sorted(set(known))[:3], "weight": "critical"})

        caps = nlp["caps_words"]
        if caps > 3:
            score += min(0.15, caps * 0.02)
            signals.append({"type": "excessive_caps", "items": [f"{caps} ALL-CAPS words"], "weight": "medium"})

        excl = nlp["exclamations"]
        if excl > 2:
            score += min(0.10, excl * 0.015)
            signals.append({"type": "exclamations", "items": [f"{excl} exclamation marks"], "weight": "low"})

        absolutist = lx.find_terms(text, lx.ABSOLUTIST)
        if len(absolutist) >= 3:
            score += 0.05
            signals.append({"type": "absolutist", "items": absolutist[:4], "weight": "low"})

        credibility = lx.find_terms(text, lx.CREDIBILITY)
        trusted = lx.find_terms(text, lx.TRUSTED_SOURCES)
        if credibility:
            score -= min(0.15, len(credibility) * 0.025)
            signals.append({"type": "credible_language", "items": credibility[:3], "weight": "reduces_score"})
        if trusted:
            score -= 0.10
            signals.append({"type": "trusted_source", "items": trusted[:3], "weight": "reduces_score"})
        if not credibility and not trusted and not nlp["has_citations"] and nlp["word_count"] >= 15:
            score += 0.08
            signals.append({"type": "no_attribution", "items": ["No attributable source language"], "weight": "low"})

        return {
            "score": max(0.0, min(1.0, score)),
            "signals": signals,
            "strong": strong, "weak": weak, "emotional": emotional,
            "credibility": credibility, "trusted": trusted, "known": known,
        }

    # ------------------------------------------------------------------
    def analyze(self, text: str) -> Dict:
        text = clean_text(text)
        nlp = self.processor.analyze(text)
        h = self._heuristic(text, nlp)
        heuristic = h["score"]

        ml_p = self.ml.predict_fake_probability(text)
        if ml_p is not None:
            w = get_settings().ml_weight
            fake_score = w * ml_p + (1 - w) * heuristic
            score_type = "hybrid"
        else:
            fake_score = heuristic
            score_type = "heuristic"
        # Display clamp: language heuristics can never justify near-certainty.
        lo, hi = (0.03, 0.97) if score_type == "hybrid" else (0.05, 0.95)
        fake_score = max(lo, min(hi, fake_score))
        real_score = 1.0 - fake_score

        if fake_score >= FAKE_THRESHOLD:
            verdict, risk, confidence = "FAKE", "HIGH", fake_score
        elif fake_score >= SUSPICIOUS_THRESHOLD:
            verdict, risk, confidence = "SUSPICIOUS", "MEDIUM", fake_score
        else:
            verdict, risk, confidence = "REAL", "LOW", real_score

        language = detect_language(text)
        reliability = "unsupported" if language != "en" else ("low" if nlp["word_count"] < SHORT_TEXT_WORDS else "normal")
        explanation = self._explain(verdict, h, nlp, score_type, reliability, ml_p)
        result = {
            "verdict": verdict,
            "label": verdict,                       # original API field name
            "verdict_label": {"FAKE": "Likely Fake News", "SUSPICIOUS": "Suspicious — Verify",
                              "REAL": "Likely Real News"}[verdict],
            "confidence": round(confidence * 100, 1),
            "fake_probability": round(fake_score * 100, 1),
            "real_probability": round(real_score * 100, 1),
            "prob_fake": round(fake_score * 100, 1),    # original API field names
            "prob_real": round(real_score * 100, 1),
            "risk_level": risk,
            "score_type": score_type,
            "heuristic_score": round(heuristic * 100, 1),
            "ml_probability_fake": None if ml_p is None else round(ml_p * 100, 1),
            "model_version": self.ml.version if score_type == "hybrid" else "heuristic-v2",
            "reliability": reliability,
            "language": language,
            "language_warning": LANGUAGE_WARNING if language != "en" else "",
            "topic": classify_topic(text),
            "signals": h["signals"],
            "red_flags": nlp["red_flags"],
            "explanation": explanation,
            "recommendations": self._recommendations(verdict),
            "limitations": DISCLAIMER,
            **{k: nlp[k] for k in (
                "sentiment", "sensationalism_score", "word_count", "readability", "flesch_score",
                "sentence_count", "has_citations")},
        }
        return result

    # ------------------------------------------------------------------
    @staticmethod
    def _explain(verdict, h, nlp, score_type, reliability, ml_p) -> List[str]:
        out: List[str] = []
        if verdict in ("FAKE", "SUSPICIOUS"):
            if h["known"]:
                out.append("🚫 Matches a known misinformation pattern: " + ", ".join(h["known"][:2]))
            if h["strong"] or h["weak"]:
                out.append("🚨 Sensational language detected: " + ", ".join((h["strong"] + h["weak"])[:4]))
            if h["emotional"]:
                out.append("😡 Emotionally charged wording: " + ", ".join(h["emotional"][:3]))
            if nlp["caps_words"] > 3:
                out.append(f"⚠️ Excessive use of ALL CAPS ({nlp['caps_words']} words)")
            if nlp["exclamations"] > 2:
                out.append(f"⚠️ {nlp['exclamations']} exclamation marks suggest emotional manipulation")
            if not h["credibility"] and not h["trusted"]:
                out.append("❌ No credible citations or source references found")
            if not out:
                out.append("📊 Weak combined signals pushed the risk score above the threshold")
        else:
            if h["credibility"] or h["trusted"]:
                out.append("✅ Attribution language found: " + ", ".join((h["trusted"] + h["credibility"])[:4]))
            if nlp["caps_words"] <= 1 and nlp["exclamations"] <= 1:
                out.append("✅ Measured tone without excessive capitalisation or punctuation")
            if not (h["strong"] or h["emotional"] or h["known"]):
                out.append("✅ No sensational, emotional or known-misinformation patterns detected")
            if not out:
                out.append("📰 No strong manipulation indicators found")
        if ml_p is not None:
            out.append(f"🤖 Trained model estimated {ml_p * 100:.0f}% probability of FAKE (blended with language heuristics)")
        else:
            out.append("🧮 Heuristic risk score from language patterns — no trained model is loaded")
        if reliability == "unsupported":
            out.append("🌐 Non-English text: this analysis is not reliable (the engine only understands English patterns)")
        if reliability == "low":
            out.append(f"📏 Short text (< {SHORT_TEXT_WORDS} words): treat this result as low reliability")
        out.append("ℹ️ A REAL verdict is not proof of accuracy — verify with trusted sources")
        return out

    @staticmethod
    def _recommendations(verdict: str) -> List[Dict[str, str]]:
        recs = [
            {"icon": "🔍", "text": "Search this topic on Google News for multiple perspectives"},
            {"icon": "✅", "text": "Check AltNews.in, FactCheck.in, or Snopes for fact-checks"},
        ]
        if verdict == "FAKE":
            recs.append({"icon": "🚫", "text": "Do not share this content — it may spread misinformation"})
            recs.append({"icon": "📞", "text": "Report to PIB Fact Check: +918799711259"})
        elif verdict == "SUSPICIOUS":
            recs.append({"icon": "⏳", "text": "Wait 24-48 hours — real stories get confirmed by multiple outlets"})
            recs.append({"icon": "🗞️", "text": "Check if BBC, Reuters, or NDTV have covered this"})
        else:
            recs.append({"icon": "📰", "text": "Content appears credible — still good to check primary sources"})
        return recs
