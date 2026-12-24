"""Streamlit glue for authentication: session state, cookie persistence, access gates.

* The browser cookie holds only a random 256-bit token; the server stores its SHA-256 hash with an expiry.
* ``current_user()`` re-validates the server-side session every 2 minutes, so logout-elsewhere / password reset /
  account deactivation take effect quickly.
* Authorization is NOT based on hidden buttons: every protected view calls ``require_user()`` and every DB query
  is filtered by that user's id.
"""
from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Optional

import streamlit as st
import streamlit.components.v1 as components

from auth import authentication as A
from config.settings import get_settings
from utils.storage import StorageUnavailable
from utils.ui import get_storage

COOKIE = "veritas_session"
REVALIDATE_SECONDS = 120
_cookie = components.declare_component("veritas_cookie", path=str(Path(__file__).parent / "cookie_component"))

USER_KEYS = ("auth_user", "auth_token", "auth_verified_at", "last_result", "chat_messages", "chat_pending", "chat_open", "detect_text", "w_detect_text",
             "url_result", "url_error", "hist_selected", "hist_confirm_clear", "ocr_text", "ocr_meta", "fc_query", "bm_confirm", "pdf_cache", "feedback_done")


def _cookie_value() -> Optional[str]:
    try:
        v = st.context.cookies.get(COOKIE)
    except Exception:                    # AppTest / very old Streamlit
        return None
    return v if isinstance(v, str) else None


def _apply_user(user: A.AuthUser) -> None:
    s = st.session_state
    s.auth_user = user
    s.auth_verified_at = time.time()
    p = user.preferences
    s.lang, s.theme = p.get("language", "en"), p.get("theme", "light")
    s.news_country, s.notif_enabled, s.voice_lang = p.get("news_region", "in"), bool(p.get("notifications", True)), p.get("voice_lang", "en-IN")


def _queue_cookie(action: str, value: str = "", days: float = 0) -> None:
    st.session_state.cookie_cmd = {"action": action, "value": value, "days": days, "nonce": uuid.uuid4().hex[:12]}


def current_user() -> Optional[A.AuthUser]:
    s = st.session_state
    stg = get_storage()
    if s.get("auth_user") is not None:
        if time.time() - s.get("auth_verified_at", 0) > REVALIDATE_SECONDS:
            fresh = A.restore_session(stg, s.get("auth_token"))
            if fresh is None and stg.ok:                  # revoked / expired / deactivated (don't log out on a DB outage)
                logout_user(revoke=False, message=None)
                return None
            if fresh is not None:
                s.auth_user, s.auth_verified_at = fresh, time.time()
        return s.auth_user
    if not s.get("cookie_checked"):
        s.cookie_checked = True
        raw = _cookie_value()
        user = A.restore_session(stg, raw) if raw else None
        if user:
            s.auth_token = raw
            _apply_user(user)
            return user
    return None


def login_user(result: A.Result) -> None:
    s = st.session_state
    s.auth_token = result.token
    _apply_user(result.user)
    s.auth_view = "landing"
    s.page = "dashboard"
    s.notif_open = None
    s.flash = None
    days = get_settings().remember_days if result.remember else 0       # 0 → session cookie (expires when browser closes)
    _queue_cookie("set", result.token, days)


def logout_user(revoke: bool = True, message: Optional[str] = "auth.logged_out") -> None:
    s = st.session_state
    if revoke:
        A.logout(get_storage(), s.get("auth_token"))
    lang = s.get("lang", "en")
    for k in USER_KEYS:
        s.pop(k, None)
    s.page, s.auth_view = "dashboard", "login"
    s.cookie_checked = True
    s.lang, s.theme = lang, "light"
    s.flash = ("ok", message) if message else None
    _queue_cookie("clear")


def require_user() -> A.AuthUser:
    """Gate for every protected view: returns the user or stops the script (login page is rendered by app.py)."""
    user = current_user()
    if user is None:
        st.session_state.auth_view = "login"
        st.warning("Please log in to continue.")
        st.stop()
    return user


def require_admin() -> A.AuthUser:
    user = require_user()
    fresh = get_storage().get_user_by_id(user.id)       # re-read from the DB – never trust client/session claims for admin rights
    if not fresh or not fresh.get("is_admin") or not fresh.get("is_active"):
        st.error("You do not have permission to view this page.")
        st.stop()
    return user


def flush_cookie_command() -> None:
    """Render the (invisible) cookie component until the browser confirms it executed the command."""
    cmd = st.session_state.get("cookie_cmd")
    if not cmd:
        return
    res = _cookie(action=cmd["action"], value=cmd["value"], days=cmd["days"], name=COOKIE, nonce=cmd["nonce"], key=f"cookie_{cmd['nonce']}", default=None)
    if res and res.get("done") == cmd["nonce"]:
        st.session_state.cookie_cmd = None
