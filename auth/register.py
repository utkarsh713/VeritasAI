"""Registration page."""
import streamlit as st

from auth import authentication as A
from auth._ui import TERMS, back_home, field_error, go, head
from utils.helpers import esc
from utils.ui import get_storage, html, t


def render() -> None:
    s = st.session_state
    errors: dict = {}
    with st.container(key="authcard"):
        head(t("auth.register"), t("auth.register_sub"))
        with st.form("register_form", border=False):
            name = st.text_input(t("auth.name"), key="reg_name", placeholder="Asha Rao", autocomplete="name")
            email = st.text_input(t("auth.email"), key="reg_email", placeholder="you@example.com", autocomplete="email")
            pw = st.text_input(t("auth.password"), key="reg_pw", type="password", autocomplete="new-password")
            html('<div class="pw-hint">At least 8 characters with a letter and a number. Avoid common passwords.</div>')
            cf = st.text_input(t("auth.confirm"), key="reg_cf", type="password", autocomplete="new-password")
            terms = st.checkbox(t("auth.terms"), key="reg_terms")
            submitted = st.form_submit_button(t("auth.register"), type="primary", use_container_width=True)
        if submitted:
            res = A.register(get_storage(), name, email, pw, cf, terms)
            if res.ok:
                s.flash = ("ok", "auth.created")
                s.auth_view = "login"
                st.rerun()
            errors = res.errors
            for f in ("full_name", "email", "password", "confirm", "terms", "_"):
                field_error(errors, f)
        with st.expander("Terms and Conditions"):
            st.markdown(TERMS)
        with st.container(key="authlinks"):
            st.button(f'{t("auth.have_account")} {t("auth.login")}', key="to_login", on_click=go("login"))
    back_home()
