"""Login page."""
import streamlit as st

from auth import authentication as A
from auth._ui import back_home, go, head
from auth.session import login_user
from utils.helpers import esc
from utils.ui import get_storage, html, t


def render() -> None:
    s = st.session_state
    with st.container(key="authcard"):
        head(t("auth.welcome_back"), t("auth.login_sub"))
        if s.get("flash"):
            kind, msg = s.flash
            html(f'<div class="notice {"ok" if kind == "ok" else "err"}">{"✅" if kind == "ok" else "⚠"} {esc(t(msg) if "." in msg and " " not in msg else msg)}</div>')
            s.flash = None
        with st.form("login_form", border=False):
            email = st.text_input(t("auth.email"), key="login_email", placeholder="you@example.com", autocomplete="email")
            password = st.text_input(t("auth.password"), key="login_password", type="password", placeholder="••••••••", autocomplete="current-password")
            remember = st.checkbox(t("auth.remember"), key="login_remember")
            submitted = st.form_submit_button(t("auth.login"), type="primary", use_container_width=True)
        if submitted:
            res = A.login(get_storage(), email, password, remember)
            if res.ok:
                login_user(res)
                st.rerun()
            html(f'<div class="notice err">⚠ {esc(res.errors.get("_", A.GENERIC_LOGIN_ERROR))}</div>')
        with st.container(key="authlinks"):
            c1, c2 = st.columns(2)
            c1.button(t("auth.forgot"), key="to_forgot", on_click=go("forgot"))
            c2.button(t("auth.register") + " →", key="to_register", on_click=go("register"))
    back_home()
