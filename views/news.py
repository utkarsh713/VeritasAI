"""Live news section (original ``#sectionNews``)."""
from datetime import datetime, timezone

import streamlit as st

from components.news_cards import card_html
from config.constants import NEWS_CATEGORIES
from core.news_engine import relative_time
from utils.helpers import esc, time_ago
from utils.ui import fetch_news, goto, html, refresh_news


def _set_cat(cat: str) -> None:
    st.session_state.news_category = cat


def _analyze_card(a: dict) -> None:
    s = st.session_state
    text = f'{a["title"]}. {a.get("description", "")}'.strip()
    s.detect_text, s.w_detect_text, s.detect_source = text, text, "news"
    s.auto_analyze, s.last_result = True, None
    goto("detect")


def render(user=None) -> None:
    s = st.session_state

    with st.container(key="newstabs"):
        cols = st.columns(len(NEWS_CATEGORIES))
        for col, (key, label) in zip(cols, NEWS_CATEGORIES):
            col.button(label, key=f"newstab_{key}", on_click=_set_cat, args=(key,),
                       type="primary" if s.news_category == key else "secondary")

    with st.spinner("Loading news..."):
        news = fetch_news(s.news_category, s.news_country)

    if news.mode == "sample":
        html('<div class="notice warn">⚠ <strong>SAMPLE DATA — not live news.</strong> No live source could be reached. Add a <code>NEWS_API_KEY</code> to <code>.env</code> '
             'or check your internet connection, then press ↻ Refresh.</div>')
    else:
        src = "NewsAPI" if news.mode == "newsapi" else "public RSS feeds"
        html(f'<div class="notice ok">🟢 Live headlines via {src} · updated {esc(time_ago(datetime.fromtimestamp(news.fetched_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))}</div>')
    for n in news.notes:
        if "SAMPLE" not in n:
            st.caption("ℹ " + n)

    if not news.articles:
        html('<div class="empty-state"><span class="big">📰</span>No articles available right now.</div>')
        return

    for row_start in range(0, len(news.articles), 3):
        cols = st.columns(3)
        for col, (i, a) in zip(cols, enumerate(news.articles[row_start:row_start + 3], start=row_start)):
            with col, st.container(key=f"newscard_{i}"):
                html(card_html(a))
                b1, b2 = st.columns(2)
                b1.button("🧠 Analyze", key=f"news_an_{i}", on_click=_analyze_card, args=(a,), use_container_width=True)
                if a.get("url"):
                    b2.link_button("↗ Open", a["url"], use_container_width=True)
                else:
                    b2.button("↗ Open", key=f"news_open_{i}", disabled=True, use_container_width=True, help="Sample article – no link")
