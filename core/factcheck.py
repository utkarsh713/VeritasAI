"""Fact Check Hub backends.  **Nothing here invents results.**

* ``search_claims`` – Google Fact Check Tools API (``GOOGLE_FACTCHECK_API_KEY``).  Without a key the result says
  external verification is unavailable.
* ``source_info`` – a small, curated, *transparent* classification of well-known fact-checkers / news outlets.
  "Unrated" does NOT mean unreliable.  This is orientation, not an endorsement or guarantee.
* ``site_search_links`` – plain search links for trusted fact-checking sites.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from urllib.parse import quote_plus, urlparse

import requests

from config.settings import get_settings

log = logging.getLogger(__name__)
API = "https://factchecktools.googleapis.com/v1alpha1/claims:search"

FACT_CHECKERS: Dict[str, str] = {
    "altnews.in": "Alt News", "boomlive.in": "BOOM", "factcheck.afp.com": "AFP Fact Check", "snopes.com": "Snopes",
    "politifact.com": "PolitiFact", "factcheck.org": "FactCheck.org", "factly.in": "Factly", "newschecker.in": "Newschecker",
    "vishvasnews.com": "Vishvas News", "fullfact.org": "Full Fact", "leadstories.com": "Lead Stories", "pib.gov.in": "PIB Fact Check",
}
NEWS_OUTLETS: Dict[str, str] = {
    "reuters.com": "Reuters", "apnews.com": "Associated Press", "bbc.com": "BBC", "bbc.co.uk": "BBC", "thehindu.com": "The Hindu",
    "ndtv.com": "NDTV", "indianexpress.com": "The Indian Express", "indiatimes.com": "Times of India", "theguardian.com": "The Guardian",
    "nytimes.com": "The New York Times", "washingtonpost.com": "The Washington Post", "aljazeera.com": "Al Jazeera",
}
CREDIBILITY_NOTE = ("Curated by this project for orientation only — not an endorsement or guarantee. "
                    "“Unrated” means the source isn't on the list, not that it is unreliable.")


def _domain(url_or_host: str) -> str:
    host = (urlparse(url_or_host if "//" in url_or_host else "//" + url_or_host).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def source_info(url_or_host: str) -> Dict[str, str]:
    d = _domain(url_or_host)
    for table, kind in ((FACT_CHECKERS, "Recognised fact-checking organisation"), (NEWS_OUTLETS, "Established news outlet")):
        for dom, name in table.items():
            if d == dom or d.endswith("." + dom):
                return {"domain": d, "name": name, "category": kind}
    return {"domain": d, "name": d or "Unknown", "category": "Unrated source"}


def site_search_links(query: str) -> List[Dict[str, str]]:
    q = quote_plus(query.strip())
    return [{"name": name, "domain": dom,
             "url": f"https://www.google.com/search?q={quote_plus('site:' + dom)}+{q}"} for dom, name in FACT_CHECKERS.items()]


@dataclass
class FactCheckResult:
    available: bool
    query: str = ""
    claims: List[Dict] = field(default_factory=list)
    error: str = ""


def parse_claims(payload: Dict) -> List[Dict]:
    out: List[Dict] = []
    for c in payload.get("claims", []) or []:
        for r in c.get("claimReview", []) or []:
            url = r.get("url") or ""
            if urlparse(url).scheme not in ("http", "https"):
                continue
            pub = r.get("publisher") or {}
            info = source_info(pub.get("site") or url)
            out.append({"claim": c.get("text", ""), "claimant": c.get("claimant", ""), "claim_date": (c.get("claimDate") or "")[:10],
                        "title": r.get("title") or c.get("text", ""), "rating": r.get("textualRating", ""), "url": url,
                        "publisher": pub.get("name") or info["name"], "review_date": (r.get("reviewDate") or "")[:10],
                        "language": r.get("languageCode", ""), "credibility": info["category"]})
    return out


def search_claims(query: str, language: str = "en", page_size: int = 10) -> FactCheckResult:
    key = get_settings().factcheck_api_key
    query = (query or "").strip()
    if not key:
        return FactCheckResult(False, query, error="no_key")
    if len(query) < 3:
        return FactCheckResult(True, query, error="too_short")
    try:
        r = requests.get(API, params={"query": query[:300], "languageCode": language, "pageSize": page_size}, timeout=10,
                         headers={"X-Goog-Api-Key": key, "User-Agent": "VeritasAI/3.0"})
        data = r.json()
        if r.status_code != 200:
            msg = (data.get("error") or {}).get("message", f"HTTP {r.status_code}")
            log.warning("Fact Check API error: %s", r.status_code)
            return FactCheckResult(False, query, error=f"api:{msg[:160]}")
        return FactCheckResult(True, query, claims=parse_claims(data))
    except requests.RequestException as exc:
        return FactCheckResult(False, query, error=f"network:{type(exc).__name__}")
    except ValueError:
        return FactCheckResult(False, query, error="api:invalid response")
