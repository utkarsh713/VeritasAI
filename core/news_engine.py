"""Live news retrieval.

Order of preference (the first one that returns articles wins):

1. **NewsAPI.org** when ``NEWS_API_KEY`` is configured;
2. **Public RSS feeds** of major outlets (no key needed) – genuinely live;
3. **Sample data** (``data/sample_news.json``) – always flagged ``sample=True``
   and *never* presented as live.  The original app shipped hard-coded 2024
   "headlines" attributed to Reuters/BBC/NDTV that were shown as live news.

Fetch errors never raise: they are returned in ``NewsResult.notes``.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from defusedxml import ElementTree as SafeET

from config.constants import NEWSAPI_QUERY, NEWS_PAGE_SIZE, RSS_FEEDS
from config.settings import BASE_DIR, get_settings

log = logging.getLogger(__name__)
UA = "VeritasAI/2.0 (+news-reader; contact: local)"


@dataclass
class NewsResult:
    articles: List[Dict]
    mode: str                       # newsapi | rss | sample
    category: str
    fetched_at: float = field(default_factory=time.time)
    notes: List[str] = field(default_factory=list)

    @property
    def live(self) -> bool:
        return self.mode in ("newsapi", "rss") and bool(self.articles)


def _safe_url(u: Optional[str]) -> Optional[str]:
    if not u:
        return None
    u = u.strip()
    p = urlparse(u)
    return u if p.scheme in ("http", "https") and p.netloc else None


def _strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", BeautifulSoup(s or "", "html.parser").get_text(" ", strip=True)).strip()


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class NewsEngine:
    def __init__(self):
        self.s = get_settings()
        self._cache: Dict[str, NewsResult] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    def fetch(self, category: str = "general", force: bool = False, country: Optional[str] = None) -> NewsResult:
        category = category if category in RSS_FEEDS else "general"
        country = (country or self.s.news_country).lower()
        key = f"{category}:{country}:{bool(self.s.news_api_key)}"
        with self._lock:
            hit = self._cache.get(key)
            if hit and not force and time.time() - hit.fetched_at < self.s.news_cache_seconds:
                return hit
        notes: List[str] = []
        articles: List[Dict] = []
        mode = "sample"
        if self.s.has_news_api:
            try:
                articles = self._from_newsapi(category, country)
                mode = "newsapi"
                if not articles:
                    notes.append("NewsAPI returned no articles for this category.")
            except Exception as exc:
                notes.append(f"NewsAPI unavailable: {exc}")
                log.warning("NewsAPI failed: %s", exc)
        if not articles:
            try:
                articles, rss_notes = self._from_rss(category)
                notes.extend(rss_notes)
                if articles:
                    mode = "rss"
            except Exception as exc:
                notes.append(f"RSS feeds unavailable: {exc}")
        if not articles:
            articles = self._sample(category)
            mode = "sample"
            notes.append("Showing SAMPLE articles – these are not live news.")
        res = NewsResult(articles=articles, mode=mode, category=category, notes=notes)
        with self._lock:
            self._cache[key] = res
        return res

    def search(self, query: str, country: Optional[str] = None) -> NewsResult:
        """Topic search.  NewsAPI ``everything`` when a key exists; otherwise only filters the latest RSS headlines
        (clearly reported as such via ``mode``/``notes``)."""
        query = (query or "").strip()[:120]
        notes: List[str] = []
        if not query:
            return NewsResult([], "sample", "search", notes=["Enter a topic to search."])
        if self.s.has_news_api:
            try:
                r = requests.get("https://newsapi.org/v2/everything", params={"q": query, "language": "en", "sortBy": "publishedAt", "pageSize": 12},
                                 timeout=8, headers={"X-Api-Key": self.s.news_api_key, "User-Agent": UA})
                data = r.json()
                if r.status_code == 200 and data.get("status") == "ok":
                    arts = [{"title": a.get("title", ""), "source": (a.get("source") or {}).get("name") or "Unknown",
                             "description": _strip_html(a.get("description") or ""), "url": _safe_url(a.get("url")),
                             "image": _safe_url(a.get("urlToImage")), "publishedAt": a.get("publishedAt"), "category": "search", "sample": False}
                            for a in data.get("articles", []) if a.get("title") and a.get("title") != "[Removed]"]
                    return NewsResult(arts[:12], "newsapi", "search", notes=notes)
                notes.append(f"NewsAPI search failed: {data.get('message', r.status_code)}")
            except Exception as exc:
                notes.append(f"NewsAPI search unavailable: {type(exc).__name__}")
        terms = [t for t in re.split(r"\W+", query.lower()) if len(t) > 2]
        found: List[Dict] = []
        for cat in ("general", "india", "world", "technology", "business"):
            res = self.fetch(cat, country=country)
            if not res.live:
                continue
            for a in res.articles:
                hay = (a["title"] + " " + a.get("description", "")).lower()
                if terms and all(t in hay for t in terms) and a["title"] not in {x["title"] for x in found}:
                    found.append(a)
        if found:
            notes.append("Matches come from the latest public RSS headlines only (set NEWS_API_KEY for full news search).")
            return NewsResult(found[:12], "rss", "search", notes=notes)
        return NewsResult([], "sample", "search", notes=notes + ["No matching live headlines found."])

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    # ------------------------------------------------------------------
    # NewsAPI
    # ------------------------------------------------------------------
    def _from_newsapi(self, category: str, country: Optional[str] = None) -> List[Dict]:
        spec = NEWSAPI_QUERY.get(category, NEWSAPI_QUERY["general"])
        params: Dict[str, object] = {"pageSize": NEWS_PAGE_SIZE}
        if "category" in spec:
            params["category"] = spec["category"]
        if "q" in spec:
            params["q"] = spec["q"]
        if "language" in spec:
            params["language"] = spec["language"]
        c = spec.get("country")
        if c is True:
            params["country"] = country or self.s.news_country
        elif isinstance(c, str):
            params["country"] = c
        resp = requests.get("https://newsapi.org/v2/top-headlines", params=params, timeout=8,
                            headers={"X-Api-Key": self.s.news_api_key, "User-Agent": UA})
        try:
            data = resp.json()
        except ValueError:
            raise RuntimeError(f"invalid response (HTTP {resp.status_code})")
        if resp.status_code != 200 or data.get("status") != "ok":
            raise RuntimeError(data.get("message") or f"HTTP {resp.status_code}")
        out = []
        for a in data.get("articles", []):
            title = (a.get("title") or "").strip()
            if not title or title == "[Removed]":
                continue
            out.append({
                "title": re.sub(r"\s+-\s+[^-]{2,40}$", "", title),
                "source": (a.get("source") or {}).get("name") or "Unknown",
                "description": _strip_html(a.get("description") or ""),
                "url": _safe_url(a.get("url")),
                "image": _safe_url(a.get("urlToImage")),
                "publishedAt": a.get("publishedAt"),
                "category": category, "sample": False,
            })
        return out[:NEWS_PAGE_SIZE]

    # ------------------------------------------------------------------
    # RSS
    # ------------------------------------------------------------------
    def _from_rss(self, category: str):
        notes: List[str] = []
        items: List[Dict] = []
        for source, url in RSS_FEEDS.get(category, []):
            try:
                r = requests.get(url, timeout=6, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml"})
                r.raise_for_status()
                items.extend(self.parse_feed(r.content, source, category))
            except Exception as exc:
                notes.append(f"{source} feed unavailable ({type(exc).__name__}).")
        seen, merged = set(), []
        for it in sorted(items, key=lambda a: a.get("publishedAt") or "", reverse=True):
            k = re.sub(r"\W+", "", it["title"].lower())[:80]
            if k not in seen:
                seen.add(k)
                merged.append(it)
        return merged[:NEWS_PAGE_SIZE], notes

    @staticmethod
    def parse_feed(xml_bytes: bytes, source: str, category: str) -> List[Dict]:
        """Parse RSS 2.0 / Atom (XXE-safe via defusedxml)."""
        root = SafeET.fromstring(xml_bytes)
        ns = {"media": "http://search.yahoo.com/mrss/", "atom": "http://www.w3.org/2005/Atom",
              "content": "http://purl.org/rss/1.0/modules/content/"}
        out: List[Dict] = []
        entries = root.findall(".//item") or root.findall(".//atom:entry", ns)
        for e in entries:
            title = _strip_html((e.findtext("title") or e.findtext("atom:title", namespaces=ns) or ""))
            if not title:
                continue
            link = e.findtext("link") or ""
            if not link:
                al = e.find("atom:link", ns)
                link = al.get("href") if al is not None else ""
            desc_raw = e.findtext("description") or e.findtext("atom:summary", namespaces=ns) or ""
            desc = _strip_html(desc_raw)
            pub = e.findtext("pubDate") or e.findtext("atom:updated", namespaces=ns) or e.findtext("atom:published", namespaces=ns)
            dt = None
            if pub:
                try:
                    dt = parsedate_to_datetime(pub)
                except (TypeError, ValueError):
                    try:
                        dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                    except ValueError:
                        dt = None
            img = None
            for tag in ("media:thumbnail", "media:content"):
                m = e.find(tag, ns)
                if m is not None and m.get("url"):
                    img = m.get("url")
                    break
            if not img:
                enc = e.find("enclosure")
                if enc is not None and (enc.get("type") or "").startswith("image"):
                    img = enc.get("url")
            if not img:
                mm = re.search(r'<img[^>]+src=["\']([^"\']+)', desc_raw)
                img = mm.group(1) if mm else None
            out.append({"title": title, "source": source, "description": desc[:400], "url": _safe_url(link),
                        "image": _safe_url(img), "publishedAt": _iso(dt), "category": category, "sample": False})
        return out

    # ------------------------------------------------------------------
    # Sample fallback (clearly labelled, no real outlet attributed)
    # ------------------------------------------------------------------
    def _sample(self, category: str) -> List[Dict]:
        try:
            data = json.loads((BASE_DIR / "data" / "sample_news.json").read_text(encoding="utf-8"))
        except Exception:
            data = []
        sel = [a for a in data if category == "general" or a.get("category") == category]
        return [{"title": a["title"], "source": "Sample data", "description": a.get("description", ""),
                 "url": None, "image": None, "publishedAt": None, "category": category, "sample": True}
                for a in (sel or data)[:NEWS_PAGE_SIZE]]


def relative_time(iso: Optional[str], now: Optional[datetime] = None) -> str:
    """'5m ago' / '3h ago' / date – mirrors the original ``formatTime``."""
    if not iso:
        return "Sample" if iso is None else "Recent"
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return "Recent"
    now = now or datetime.now(timezone.utc)
    mins = int((now - d).total_seconds() // 60)
    if mins < 0:
        return "Just now"
    if mins < 60:
        return f"{mins}m ago"
    if mins < 1440:
        return f"{mins // 60}h ago"
    return d.strftime("%d %b %Y")
