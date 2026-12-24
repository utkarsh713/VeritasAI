"""Breaking-news ticker (red bar).  Shows real headlines only."""
import streamlit as st

from utils.helpers import esc


def ticker_html(news) -> str:
    if news.live:
        items = [a["title"] for a in news.articles[:10]]
        label, items = "BREAKING NEWS", [f"🔴 {esc(t)}" for t in items]
    else:
        label = "OFFLINE"
        items = ["⚠️ Live headlines unavailable — check your internet connection or add NEWS_API_KEY to .env. Sample articles are not live news."]
    doubled = items + items
    track = "".join(f'<span class="ticker-item">{t}</span>' for t in doubled)
    return (f'<span class="vx-fixed"></span><div class="ticker-bar"><div class="ticker-label"><div class="live-dot"></div>{label}</div>'
            f'<div class="ticker-track-wrap"><div class="ticker-track" id="tickerTrack">{track}</div></div></div>')


def render_ticker(news) -> None:
    st.markdown(ticker_html(news), unsafe_allow_html=True)
