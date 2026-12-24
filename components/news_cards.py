"""News card markup (image, source, title, description, time)."""
from core.news_engine import relative_time
from utils.helpers import esc, truncate


def card_html(a: dict) -> str:
    img = a.get("image")
    if img:
        image = f'<div class="news-card-img" style="background:var(--bg3) center/cover no-repeat url(&quot;{esc(img)}&quot;)"></div>'
    else:
        image = '<div class="news-card-img noimg">📰</div>'
    tag = '<span class="sample-tag">SAMPLE</span>' if a.get("sample") else ""
    desc = f'<div class="news-card-desc">{esc(truncate(a.get("description", ""), 160))}</div>' if a.get("description") else ""
    when = "Sample — not live" if a.get("sample") else relative_time(a.get("publishedAt") or "") if a.get("publishedAt") else "Recent"
    return (f'<div class="news-card">{image}<div class="news-card-body"><div class="news-card-source">{esc(a.get("source", "Unknown"))}{tag}</div>'
            f'<div class="news-card-title">{esc(a["title"])}</div>{desc}'
            f'<div class="news-card-meta"><span class="news-card-time"><i class="fas fa-clock" style="margin-right:4px"></i>{esc(when)}</span></div></div></div>')
