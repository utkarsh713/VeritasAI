"""Safe article extraction from a URL.

Replaces the original ``/api/analyze-url`` which stripped tags with a regex
(keeping <script>/<style> text, dropping the first 50 words) and performed
**no SSRF protection** – any URL, including ``http://localhost`` or cloud
metadata endpoints, could be fetched by the server.

Protections implemented here
----------------------------
1. only ``http``/``https`` on ports 80/443, no credentials in the URL;
2. host names such as ``localhost`` / ``*.local`` / ``*.internal`` rejected;
3. every resolved IP must be globally routable (no loopback, private,
   link-local, CGNAT, multicast, reserved, IPv4-mapped private …);
4. redirects are followed **manually** (max 5) and each hop is re-validated;
5. a connect-time guard re-checks the *actual* IP being connected to, which
   closes DNS-rebinding (TOCTOU) gaps between validation and connection;
6. response size (2 MB) and time limits; only HTML/text content types;
7. system proxy settings are ignored for these requests.
"""
from __future__ import annotations

import ipaddress
import logging
import re
import socket
import threading
from dataclasses import dataclass
from typing import List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
import urllib3.util.connection as _u3conn
from bs4 import BeautifulSoup

from config.constants import MAX_CHARS

log = logging.getLogger(__name__)

ALLOWED_PORTS = {80, 443}
MAX_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 5
TIMEOUT = (5, 10)           # connect, read
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36 VeritasAI/2.0")
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".intranet", ".lan", ".home", ".corp", ".localdomain")


class ExtractionError(Exception):
    """User-presentable failure.  ``kind`` is one of:
    invalid, blocked, network, timeout, http, unsupported, paywall, empty."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


class BlockedAddressError(OSError):
    pass


@dataclass
class Article:
    url: str
    final_url: str
    title: str
    text: str
    total_words: int
    truncated: bool
    site: str


# ---------------------------------------------------------------------------
# IP / URL validation
# ---------------------------------------------------------------------------
def is_public_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str.split("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if isinstance(ip, ipaddress.IPv6Address) and ip.sixtofour:
        ip = ip.sixtofour
    return bool(ip.is_global and not ip.is_multicast and not ip.is_loopback
                and not ip.is_private and not ip.is_link_local and not ip.is_reserved
                and not ip.is_unspecified)


def _resolve(host: str, port: int) -> List[str]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise ExtractionError("network", "Could not resolve that website's address. Check the URL and your internet connection.")
    return sorted({i[4][0] for i in infos})


def validate_url(url: str) -> str:
    """Validate and normalise a user-supplied URL.  Raises :class:`ExtractionError`."""
    url = (url or "").strip()
    if not url:
        raise ExtractionError("invalid", "Please enter an article URL.")
    if len(url) > 2048:
        raise ExtractionError("invalid", "That URL is too long.")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        if re.match(r"^[\w.-]+\.[a-zA-Z]{2,}(/|$)", url):
            url = "https://" + url                  # "example.com/news" → https://…
        else:
            raise ExtractionError("invalid", "Please enter a valid URL starting with http:// or https://")
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        raise ExtractionError("invalid", "Only http:// and https:// links are supported.")
    if not p.hostname:
        raise ExtractionError("invalid", "That URL has no website name.")
    if p.username or p.password:
        raise ExtractionError("blocked", "URLs containing credentials are not allowed.")
    try:
        port = p.port or (443 if p.scheme == "https" else 80)
    except ValueError:
        raise ExtractionError("invalid", "That URL has an invalid port.")
    if port not in ALLOWED_PORTS:
        raise ExtractionError("blocked", f"Port {port} is not allowed. Only standard web ports (80/443) are supported.")
    host = p.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith(BLOCKED_SUFFIXES) or "." not in host and not _looks_ip(host):
        raise ExtractionError("blocked", "Local or internal addresses cannot be analyzed.")
    ips = [host] if _looks_ip(host) else _resolve(host, port)
    bad = [ip for ip in ips if not is_public_ip(ip)]
    if bad:
        raise ExtractionError("blocked", "That address points to a private or internal network and cannot be analyzed.")
    return url


def _looks_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Connect-time guard (anti DNS-rebinding)
# ---------------------------------------------------------------------------
_tls = threading.local()
_orig_create_connection = _u3conn.create_connection


def _guarded_create_connection(address, *args, **kwargs):
    if getattr(_tls, "guard", False):
        host, port = address[0], address[1]
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        ips = [i[4][0] for i in infos]
        if any(not is_public_ip(ip) for ip in ips):
            raise BlockedAddressError("VERITAS_BLOCKED_ADDRESS")
        last: Optional[OSError] = None
        for ip in ips:                              # connect to the IP we just validated
            try:
                return _orig_create_connection((ip, port), *args, **kwargs)
            except OSError as exc:
                last = exc
        raise last or OSError("connection failed")
    return _orig_create_connection(address, *args, **kwargs)


_u3conn.create_connection = _guarded_create_connection


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------
def _http_get(url: str) -> Tuple[requests.Response, bytes, str]:
    """GET with manual, validated redirects.  Returns (response, body, final_url)."""
    session = requests.Session()
    session.trust_env = False                       # ignore system proxies
    session.max_redirects = MAX_REDIRECTS
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,text/plain;q=0.5,*/*;q=0.1",
               "Accept-Language": "en-US,en;q=0.8"}
    _tls.guard = True
    try:
        current = url
        for _hop in range(MAX_REDIRECTS + 1):
            current = validate_url(current)         # re-validate EVERY hop
            resp = session.get(current, headers=headers, timeout=TIMEOUT, stream=True, allow_redirects=False)
            if resp.is_redirect or resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("Location")
                try:
                    resp.close()
                except Exception:
                    pass
                if not loc:
                    raise ExtractionError("http", "The website sent an invalid redirect.")
                current = urljoin(current, loc)
                continue
            body = bytearray()
            for chunk in resp.iter_content(chunk_size=16384):
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    resp.close()
                    raise ExtractionError("unsupported", "That page is too large to analyze (over 2 MB).")
            return resp, bytes(body), current
        raise ExtractionError("http", "Too many redirects.")
    except ExtractionError:
        raise
    except requests.exceptions.SSLError:
        raise ExtractionError("network", "Secure connection (SSL) to that website failed.")
    except (requests.exceptions.ConnectTimeout, requests.exceptions.ReadTimeout):
        raise ExtractionError("timeout", "The website took too long to respond. Try again later.")
    except requests.exceptions.TooManyRedirects:
        raise ExtractionError("http", "Too many redirects.")
    except requests.exceptions.RequestException as exc:
        if "VERITAS_BLOCKED_ADDRESS" in repr(exc) or "VERITAS_BLOCKED_ADDRESS" in str(exc.__cause__ or ""):
            raise ExtractionError("blocked", "That address points to a private or internal network and cannot be analyzed.")
        log.info("URL fetch failed: %s", exc)
        raise ExtractionError("network", "Could not connect to that website. Check the URL and your internet connection.")
    except BlockedAddressError:
        raise ExtractionError("blocked", "That address points to a private or internal network and cannot be analyzed.")
    finally:
        _tls.guard = False


# ---------------------------------------------------------------------------
# Content extraction
# ---------------------------------------------------------------------------
_NOISE_ATTR = re.compile(r"(comment|promo|advert|ad-|ads-|share|social|related|sidebar|newsletter|cookie|"
                         r"subscribe|popup|banner|menu|breadcrumb|widget|outbrain|taboola|recommend|footer|"
                         r"signup|sign-up|login|modal)", re.I)
_PAYWALL = re.compile(r"(subscribe to (?:continue|read|unlock)|subscribers? only|sign in to (?:read|continue)|"
                      r"log in to (?:read|continue)|become a member to|create a free account to (?:read|continue)|"
                      r"this (?:article|content|story) is (?:for|available to) (?:subscribers|members)|"
                      r"you have reached your (?:free )?(?:article|reading) limit|paywall)", re.I)
_BOILERPLATE = re.compile(r"^(all rights reserved|copyright|©|follow us|read more|advertisement|click here|"
                          r"sign up|subscribe|also read|related:|share this|this site uses cookies)", re.I)


def _meta(soup: BeautifulSoup, *names: str) -> str:
    for n in names:
        tag = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
        if tag and tag.get("content"):
            return tag["content"].strip()
    return ""


def extract_article(html: bytes | str, base_url: str = "") -> Tuple[str, str, bool]:
    """Return ``(title, body_text, paywall_suspected)`` from raw HTML."""
    soup = BeautifulSoup(html, "html.parser")
    title = _meta(soup, "og:title", "twitter:title")
    if not title:
        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else (soup.title.get_text(" ", strip=True) if soup.title else "")
    description = _meta(soup, "og:description", "description", "twitter:description")
    page_text_for_paywall = soup.get_text(" ", strip=True)[:60000]

    for tag in soup(["script", "style", "noscript", "iframe", "svg", "form", "nav", "header", "footer",
                     "aside", "button", "select", "template", "canvas", "video", "audio"]):
        tag.decompose()
    for tag in soup.find_all(True):
        if tag.attrs is None:
            continue
        ident = " ".join([tag.get("id", "") or "", " ".join(tag.get("class", []) or [])])
        if ident.strip() and _NOISE_ATTR.search(ident) and tag.name not in ("html", "body", "article", "main"):
            tag.decompose()

    candidates = soup.select("article, [itemprop=articleBody], main, [role=main], "
                             "div[class*=article-body], div[class*=story-body], div[class*=post-content], "
                             "div[class*=entry-content], div[class*=article-content], div[class*=story-content]")
    if not candidates:
        candidates = [soup.body or soup]

    def paragraphs(node) -> List[str]:
        out = []
        for p in node.find_all(["p", "h2", "h3", "li", "blockquote"]):
            t = re.sub(r"\s+", " ", p.get_text(" ", strip=True))
            if p.name in ("h2", "h3"):
                if 15 <= len(t) <= 160:
                    out.append(t)
                continue
            if len(t) >= 40 and not _BOILERPLATE.match(t):
                out.append(t)
        return out

    best: List[str] = []
    for node in candidates:
        paras = paragraphs(node)
        if sum(map(len, paras)) > sum(map(len, best)):
            best = paras
    # de-duplicate consecutive repeated paragraphs
    seen, cleaned = set(), []
    for p in best:
        if p not in seen:
            seen.add(p)
            cleaned.append(p)
    body = "\n\n".join(cleaned).strip()
    if len(body) < 100 and description:
        body = (body + "\n\n" + description).strip()
    paywall = bool(_PAYWALL.search(page_text_for_paywall)) and len(body) < 1500
    return title.strip(), body, paywall


def _truncate(text: str, limit: int = MAX_CHARS) -> Tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    cut = text[:limit]
    m = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("\n"))
    return (cut[: m + 1] if m > limit * 0.6 else cut).strip(), True


def fetch_article(url: str) -> Article:
    """Validate → fetch → extract.  Raises :class:`ExtractionError` on any problem."""
    url = validate_url(url)
    resp, body, final_url = _http_get(url)
    status = resp.status_code
    if status in (401, 402):
        raise ExtractionError("paywall", "This article appears to require a subscription or login (paywall).")
    if status == 403 or status == 429:
        raise ExtractionError("http", "The website blocked automated access (HTTP %d). Copy the article text into the Detector instead." % status)
    if status == 404 or status == 410:
        raise ExtractionError("http", "Page not found (HTTP %d). Check the URL." % status)
    if status >= 400:
        raise ExtractionError("http", f"The website returned an error (HTTP {status}).")
    ctype = (resp.headers.get("Content-Type") or "").lower()
    if ctype and not any(t in ctype for t in ("html", "xml", "text/plain")):
        raise ExtractionError("unsupported", f"Unsupported content type ({ctype.split(';')[0]}). Only web pages / articles are supported.")
    if not body.strip():
        raise ExtractionError("empty", "The page was empty.")
    title, text, paywall = extract_article(body, final_url)
    if len(text) < 100:
        if paywall:
            raise ExtractionError("paywall", "This article appears to be behind a paywall or login, so only a teaser was available.")
        raise ExtractionError("empty", "Could not extract enough article text. The page may load its content with JavaScript "
                                       "or may not be a news article. Try pasting the text into the Detector.")
    total_words = len(text.split())
    text, truncated = _truncate(text)
    return Article(url=url, final_url=final_url, title=title[:300], text=text, total_words=total_words,
                   truncated=truncated, site=urlparse(final_url).hostname or "")
