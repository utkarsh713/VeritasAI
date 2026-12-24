"""Streamlit-specific helpers: CSS injection, HTML rendering, cached resources, session state."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import streamlit as st

from config.constants import EXAMPLES
from config.settings import BASE_DIR, get_settings
from core.chatbot_engine import ChatbotEngine
from core.detector import FakeNewsDetector
from core.news_engine import NewsEngine, NewsResult
from utils.helpers import compact, esc  # noqa: F401  (re-exported)
from utils.storage import Storage

logging.basicConfig(level=getattr(logging, get_settings().log_level, logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")

CSS_DIR = BASE_DIR / "assets" / "css"


def html(markup: str, *, cls: str = "vx") -> None:
    """Render trusted markup (all dynamic values must already be ``esc``-aped)."""
    st.markdown(f'<div class="{cls}">{compact(markup)}</div>', unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _read_css(theme: str = "light") -> str:
    files = ["style.css", "streamlit.css", "saas.css"] + (["light.css"] if theme == "light" else [])
    return "\n".join((CSS_DIR / f).read_text(encoding="utf-8") for f in files)


def inject_css() -> None:
    st.markdown(f"<style>{_read_css(st.session_state.get('theme', 'light'))}</style>", unsafe_allow_html=True)


# ── cached singletons ─────────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def get_storage() -> Storage:
    return Storage()


@st.cache_resource(show_spinner=False)
def get_detector() -> FakeNewsDetector:
    return FakeNewsDetector()


@st.cache_resource(show_spinner=False)
def get_news_engine() -> NewsEngine:
    return NewsEngine()


@st.cache_resource(show_spinner=False)
def get_chatbot() -> ChatbotEngine:
    return ChatbotEngine()


@st.cache_data(ttl=get_settings().news_cache_seconds, show_spinner=False)
def fetch_news(category: str, country: str) -> NewsResult:
    return get_news_engine().fetch(category, country=country)


def refresh_news() -> None:
    fetch_news.clear()
    get_news_engine().clear_cache()


# ── session state ─────────────────────────────────────────────────────────
GREETING = ("Hi! I'm **VERA** — Verified Real-time Analysis Assistant. I can help you:\n\n"
            "📰 Explain detection results\n🔍 Describe fake-news patterns\n✅ Find trusted sources\n"
            "📊 Answer questions about media literacy\n\nHow can I help you today?")


def init_state() -> None:
    d = st.session_state
    defaults = {
        "page": "detect", "detect_text": "", "detect_source": "text", "detect_error": None,
        "last_result": None, "news_category": "general", "news_country": get_settings().news_country,
        "chat_open": False, "chat_messages": [{"role": "assistant", "content": GREETING, "mode": "greeting"}],
        "chat_pending": False, "notif_open": None, "notif_index": 0, "notif_enabled": True,
        "voice_lang": "en-IN", "voice_last_id": None, "voice_status": "",
        "url_value": "", "url_result": None, "url_error": None,
        "hist_page": 1, "hist_search": "", "hist_verdict": "ALL", "hist_confirm_clear": False,
        "hist_selected": None, "auto_analyze": False,
        "lang": "en", "theme": "light", "auth_view": "landing", "flash": None, "cookie_cmd": None, "cookie_checked": False,
        "hist_from": None, "hist_to": None, "hist_sort": "newest", "bm_search": "", "bm_page": 1, "fc_query": "", "ocr_text": "", "ocr_meta": None,
    }
    for k, v in defaults.items():
        d.setdefault(k, v)


def t(key: str, **fmt) -> str:
    """Translate a UI string using the current session language."""
    from utils.i18n import tr
    return tr(key, st.session_state.get("lang", "en"), **fmt)


def goto(page: str) -> None:
    st.session_state.page = page

