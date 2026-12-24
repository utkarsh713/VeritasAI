"""Pure helper functions (no Streamlit imports → easy to unit-test)."""
from __future__ import annotations

import html as _html
import re
from datetime import datetime, timezone
from typing import Optional


def esc(value) -> str:
    """HTML-escape any value for safe interpolation into markup.

    Also neutralises ``$`` so Streamlit's markdown never treats "$50M … $20M" as LaTeX.
    (The original UI injected unescaped text via ``innerHTML`` – an XSS hole.)
    """
    return _html.escape("" if value is None else str(value), quote=True).replace("$", "&#36;")


def compact(markup: str) -> str:
    """Remove newlines/indentation so Streamlit's markdown doesn't see code blocks or paragraph breaks."""
    s = re.sub(r"(?<=[^>\s])[ \t]*\n\s*(?=[^<\s])", " ", markup.strip())     # a wrapped line inside text keeps its word break
    return re.sub(r"\s*\n\s*", "", s)


def fmt_int(n) -> str:
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "–"


def fmt_pct(v: Optional[float], digits: int = 1) -> str:
    return "–" if v is None else f"{v:.{digits}f}%"


def format_bold(text: str) -> str:
    """Escape, then convert **bold** and newlines (what the original chat widget did)."""
    out = esc(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<![\*\w])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\*\w])", r"<em>\1</em>", out)
    return out.replace("\n", "<br>")


def time_ago(iso: Optional[str], now: Optional[datetime] = None) -> str:
    """Relative time for UTC ISO strings (``2026-12-20T10:00:00Z``)."""
    if not iso:
        return "–"
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return "–"
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    mins = int((now - d).total_seconds() // 60)
    if mins < 1:
        return "just now"
    if mins < 60:
        return f"{mins}m ago"
    if mins < 1440:
        return f"{mins // 60}h ago"
    if mins < 10080:
        return f"{mins // 1440}d ago"
    return d.strftime("%d %b %Y")


def truncate(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"
