"""VeritasAI – multi-user AI fake-news detection platform (Streamlit).

Run with:  streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="VeritasAI — Verify. Analyze. Trust.", page_icon="🔍", layout="wide", initial_sidebar_state="auto")

from auth import login, password_reset, register                      # noqa: E402
from auth.session import current_user, flush_cookie_command, logout_user  # noqa: E402
from components.chatbot import render_chat                              # noqa: E402
from components.shell import render_sidebar, render_topbar              # noqa: E402
from components.ticker import render_ticker                             # noqa: E402
from utils.helpers import esc                                           # noqa: E402
from utils.ui import fetch_news, get_storage, html, init_state, inject_css, t  # noqa: E402
from views import (about, admin, analytics, analyzer, bookmarks, dashboard, factcheck, history, image_analyzer,  # noqa: E402
                   landing, news, settings, url_analyzer, vera, help_support)
 
PAGES = {  # page key -> (module, title key)
    "dashboard": (dashboard, "nav.dashboard"), "detect": (analyzer, "nav.detector"), "news": (news, "nav.news"), "url": (url_analyzer, "nav.url"),
    "image": (image_analyzer, "nav.image"), "factcheck": (factcheck, "nav.factcheck"), "history": (history, "nav.history"),
    "analytics": (analytics, "nav.analytics"), "bookmarks": (bookmarks, "nav.bookmarks"), "vera": (vera, "nav.vera"),
    "settings": (settings, "nav.settings"), "help": (help_support, "help.title"), "admin": (admin, "nav.admin"),
}


def _db_banner() -> None:
    stg = get_storage()
    ds = stg.status
    if ds.ok and not ds.fallback:
        return
    if ds.ok:
        html(f'<div class="notice warn">🗄️ <strong>MySQL is unavailable — using the local SQLite fallback.</strong> Data is saved to <code>{esc(ds.target)}</code>, not MySQL. {esc(ds.mysql_error or "")}</div>')
    else:
        html(f'<div class="notice err">🗄️ <strong>No database available.</strong> Sign-in and saving are disabled. {esc(ds.mysql_error or "")}</div>')
    st.button("↻ Retry database connection", key="db_retry", on_click=stg.connect)


def _public(token: str | None) -> None:
    s = st.session_state
    if token:
        s.auth_view = "reset"
    view = s.auth_view
    if view == "login":
        login.render()
    elif view == "register":
        register.render()
    elif view == "forgot":
        password_reset.render_forgot()
    elif view == "reset" and token:
        password_reset.render_reset(token)
    else:
        landing.render()


def _private(user) -> None:
    s = st.session_state
    page = s.page if s.page in PAGES else "dashboard"
    if page == "admin" and not user.is_admin:
        page = "dashboard"
    module, title_key = PAGES[page]
    render_sidebar(user, logout_user)
    if page == "dashboard":
        render_topbar(user, t("dash.welcome", name=user.full_name.split()[0]), t("dash.subtitle"), logout_user)
    else:
        render_topbar(user, t(title_key), "", logout_user)
    _db_banner()
    module.render(user)
    html('<div class="footer"><p>VeritasAI — Verify. Analyze. Trust. &nbsp;|&nbsp; A REAL verdict is not proof of accuracy — always verify with multiple trusted sources.</p></div>')
    with st.expander("ℹ️ About, methodology & limitations"):
        about.render()
    if page != "vera":
        render_chat()


def main() -> None:
    init_state()
    token = st.query_params.get("reset_token")
    user = current_user()
    inject_css()
    render_ticker(fetch_news("general", st.session_state.news_country))
    if user is None:
        _public(token if isinstance(token, str) and token else None)
    else:
        _private(user)
    flush_cookie_command()


main()
