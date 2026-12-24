"""Shared bits for the public auth pages."""
import streamlit as st

from utils.helpers import esc
from utils.ui import html, t

TERMS = """**Terms & Conditions (summary)**

1. VeritasAI provides an *automated, language-based risk assessment*. It does not verify facts and can be wrong.
2. You are responsible for how you use the results and must not present them as proof of truth or falsehood.
3. Your analyses, bookmarks and feedback are stored in your account and visible only to you (and to the server administrator).
4. Do not upload content you have no right to analyze. Uploaded images are processed in memory and are not stored.
5. This project is provided "as is", without warranty.

*These are sample terms for this academic/demo project — replace them with your own legal text before a public launch.*"""


def head(title: str, sub: str) -> None:
    html(f'<div class="auth-head"><div class="logo-icon">🔍</div><h2>{esc(title)}</h2><p>{esc(sub)}</p></div>')


def back_home() -> None:
    def _go():
        st.session_state.auth_view = "landing"
    st.button(t("auth.back_home"), key="auth_back", on_click=_go)


def field_error(errors: dict, name: str) -> None:
    if errors.get(name):
        html(f'<div class="notice err" style="margin:-6px 0 10px;padding:8px 12px;font-size:12.5px">⚠ {esc(errors[name])}</div>')


def go(view: str):
    def _cb():
        st.session_state.auth_view = view
    return _cb
