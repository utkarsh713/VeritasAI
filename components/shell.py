"""Authenticated application shell: custom sidebar + top bar (search, alerts, profile)."""
import streamlit as st

from core.news_engine import relative_time
from utils.helpers import esc
from utils.ui import fetch_news, goto, html, t

NAV = [("dashboard", "nav.dashboard", "📊"), ("detect", "nav.detector", "🎯"), ("news", "nav.news", "📰"), ("url", "nav.url", "🔗"),
       ("image", "nav.image", "🖼️"), ("factcheck", "nav.factcheck", "✅"), ("history", "nav.history", "🕘"), ("analytics", "nav.analytics", "📈"),
       ("bookmarks", "nav.bookmarks", "🔖"), ("vera", "nav.vera", "🤖"), ("settings", "nav.settings", "⚙️"), ("help", "help.title", "?")]


def _initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    return ((parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")) if parts else "?").upper()


def render_sidebar(user, on_logout) -> None:
    page = st.session_state.page
    st.markdown(f"<style>.st-key-nav_{page} button{{background:linear-gradient(90deg,rgba(113,60,255,.28),rgba(22,139,255,.10))!important;color:#fff!important;"
                f"border-color:rgba(113,60,255,.45)!important}}</style>", unsafe_allow_html=True)
    with st.sidebar:
        html('<div class="side-brand"><div class="logo-icon">🔍</div><div class="bt">Veritas<span>AI</span></div></div>')
        for key, label, icon in NAV:
            st.button(f"{icon}  {t(label)}", key=f"nav_{key}", on_click=goto, args=(key,))
        if user.is_admin:
            st.button(f"🛡️  {t('nav.admin')}", key="nav_admin", on_click=goto, args=("admin",))
        st.button(f"🚪  {t('nav.logout')}", key="nav_logout", on_click=on_logout)
        html(f'<div class="side-user"><div class="avatar">{esc(_initials(user.full_name))}</div><div><div class="un">{esc(user.full_name)}</div>'
             f'<div class="ue">{esc(user.email)}</div></div></div>')


def _search_cb() -> None:
    s = st.session_state
    q = (s.get("topbar_search") or "").strip()
    if q:
        s.hist_search, s.hist_page, s.page = q[:200], 1, "history"
    s.topbar_search = ""


def render_topbar(user, title: str, subtitle: str, on_logout) -> None:
    s = st.session_state
    with st.container(key="topbar"):
        c1, c2, c3, c4 = st.columns([3.2, 2.4, 0.6, 1.5], vertical_alignment="center")
        c1.markdown(f'<div class="vx topbar-title"><div class="hi">{esc(title)}</div><div class="sub">{esc(subtitle)}</div></div>', unsafe_allow_html=True)
        c2.text_input("Search", key="topbar_search", placeholder="🔎 " + t("dash.search_ph"), label_visibility="collapsed", on_change=_search_cb)
        with c3.popover("🔔"):
            st.markdown("**" + ("Breaking headlines" if s.lang == "en" else "ताज़ा सुर्खियाँ") + "**")
            if not s.notif_enabled:
                st.caption("Alerts are turned off in Settings." if s.lang == "en" else "अलर्ट सेटिंग्स में बंद हैं।")
            else:
                news = fetch_news("general", s.news_country)
                if news.live:
                    rows = "".join(f'<div class="notif-item"><a href="{esc(a.get("url") or "#")}" target="_blank" rel="noopener noreferrer">{esc(a["title"])}</a>'
                                   f'<small>{esc(a.get("source", ""))} · {esc(relative_time(a.get("publishedAt") or ""))}</small></div>' for a in news.articles[:5])
                    html(rows)
                else:
                    html('<div class="notif-item">No live headlines right now. Check your connection or add <code>NEWS_API_KEY</code>. Sample articles are never shown as alerts.</div>')
        with c4.popover("👤 " + user.full_name.split()[0]):
            html(f'<div class="kv"><span>{esc(t("set.name"))}</span><span>{esc(user.full_name)}</span></div><div class="kv"><span>{esc(t("set.email"))}</span><span>{esc(user.email)}</span></div>')
            st.button("⚙️ " + t("nav.settings"), key="pf_settings", on_click=goto, args=("settings",), use_container_width=True)
            st.button("🚪 " + t("nav.logout"), key="pf_logout", on_click=on_logout, use_container_width=True)
