"""Keyword-based topic / theme tagging.

This is a transparent keyword classifier (not a trained model).  It is used to
fill the analytics "Category Distribution" and "Trending Topics" panels from
real stored detections instead of the random numbers used by the original app.
"""
from __future__ import annotations

import re
from typing import Dict, List, Pattern, Tuple

CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    "Politics": ["election", "minister", "parliament", "government", "senate", "congress",
                 "vote", "voters", "party", "president", "prime minister", "court",
                 "supreme court", "policy", "bjp", "democrat", "republican", "campaign", "lawmakers"],
    "Technology": ["technology", "tech", "ai", "artificial intelligence", "software", "app",
                   "cyber", "cybersecurity", "startup", "robot", "chip", "internet",
                   "smartphone", "data", "algorithm", "satellite", "isro", "google", "meta"],
    "Health": ["health", "vaccine", "vaccines", "doctor", "doctors", "hospital", "cancer",
               "disease", "virus", "covid", "medicine", "drug", "patients", "who", "cure",
               "treatment", "pharma", "medical", "diet"],
    "Sports": ["cricket", "football", "match", "tournament", "olympic", "olympics", "ipl",
               "score", "team india", "world cup", "tennis", "coach", "athlete", "league"],
    "Business": ["market", "stock", "sensex", "nifty", "economy", "economic", "inflation",
                 "rbi", "bank", "investors", "gdp", "trade", "company", "profit", "shares",
                 "funding", "revenue", "rupee", "dollar"],
    "Entertainment": ["movie", "film", "bollywood", "actor", "actress", "celebrity", "music",
                      "album", "box office", "series", "netflix", "concert", "award"],
    "Science": ["research", "scientists", "study", "space", "nasa", "climate", "planet",
                "species", "physics", "discovery", "mission", "moon", "mars"],
}

# Finer-grained "themes" for the trending list.
THEMES: Dict[str, List[str]] = {
    "AI & Technology": ["ai", "artificial intelligence", "chatgpt", "machine learning", "algorithm", "robot"],
    "Elections & Politics": ["election", "elections", "vote", "voters", "campaign", "parliament", "minister"],
    "Climate & Environment": ["climate", "global warming", "emissions", "pollution", "carbon", "flood"],
    "Cybersecurity": ["cyber", "cybersecurity", "hack", "hacked", "malware", "data breach", "phishing"],
    "Economy & Markets": ["economy", "inflation", "sensex", "nifty", "stock market", "gdp", "rbi", "recession"],
    "Space": ["isro", "nasa", "satellite", "rocket", "moon", "mars", "space mission"],
    "Cricket & Sports": ["cricket", "ipl", "world cup", "tournament", "olympic", "football"],
    "Health & Medicine": ["vaccine", "vaccines", "cancer", "covid", "hospital", "virus", "cure", "pharma"],
    "Conspiracy Claims": ["conspiracy", "hoax", "deep state", "plandemic", "mind-control", "cover-up", "chemtrails"],
    "Government & Law": ["supreme court", "court", "law", "bill", "policy", "government"],
}


def _compile(words: List[str]) -> Pattern[str]:
    parts = [re.escape(w).replace(r"\ ", r"\s+") for w in words]
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(parts) + r")(?![a-z0-9])", re.IGNORECASE)


_CAT_RX = {k: _compile(v) for k, v in CATEGORY_KEYWORDS.items()}
_THEME_RX = {k: _compile(v) for k, v in THEMES.items()}


def classify_topic(text: str) -> str:
    """Return the best matching category or ``Other``."""
    best, best_n = "Other", 0
    for cat, rx in _CAT_RX.items():
        n = len(rx.findall(text or ""))
        if n > best_n:
            best, best_n = cat, n
    return best


def find_themes(text: str) -> List[str]:
    return [k for k, rx in _THEME_RX.items() if rx.search(text or "")]
