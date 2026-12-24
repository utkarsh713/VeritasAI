"""Forgot-password and reset-password pages."""
import streamlit as st

from auth import authentication as A
from auth._ui import back_home, field_error, go, head
from config.settings import get_settings
from utils.helpers import esc
from utils.ui import get_storage, html, t


def render_forgot() -> None:
    s = get_settings()
    with st.container(key="authcard"):
        head("Reset your password", "Enter your account email and we'll send you a reset link.")
        with st.form("forgot_form", border=False):
            email = st.text_input(t("auth.email"), key="forgot_email", placeholder="you@example.com")
            sent = st.form_submit_button("Send reset link", type="primary", use_container_width=True)
        if sent:
            res = A.request_password_reset(get_storage(), email)
            if res.ok:
                html('<div class="notice ok">✅ If an account exists for that email, reset instructions have been sent. The link is valid for 30 minutes and works once.</div>')
                if not s.smtp_configured:
                    html('<div class="notice info">🛠 <strong>Development mode:</strong> no SMTP server is configured, so the reset link was written to the '
                         '<em>server console</em> and <code>data/dev_reset_links.log</code> (never shown here). See README → “Password reset”.</div>')
            else:
                for f in ("email", "_"):
                    field_error(res.errors, f)
        with st.container(key="authlinks"):
            st.button("← " + t("auth.login"), key="forgot_to_login", on_click=go("login"))
    back_home()


def render_reset(token: str) -> None:
    stg = get_storage()
    with st.container(key="authcard"):
        head("Choose a new password", "Pick a strong password you haven't used before.")
        if not A.check_reset_token(stg, token):
            html('<div class="notice err">⚠ This reset link is invalid or has expired. Please request a new one.</div>')
            st.button("Request a new link", key="reset_new", on_click=go("forgot"))
            return
        with st.form("reset_form", border=False):
            pw = st.text_input("New password", key="reset_pw", type="password", autocomplete="new-password")
            cf = st.text_input(t("auth.confirm"), key="reset_cf", type="password", autocomplete="new-password")
            ok = st.form_submit_button("Update password", type="primary", use_container_width=True)
        if ok:
            res = A.reset_password(stg, token, pw, cf)
            if res.ok:
                st.query_params.clear()
                st.session_state.flash = ("ok", "Password updated. Please log in with your new password.")
                st.session_state.auth_view = "login"
                st.rerun()
            for f in ("password", "confirm", "_"):
                field_error(res.errors, f)
