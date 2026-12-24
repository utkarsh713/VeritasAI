"""News Detector (text / voice / news-card input)."""
import random
import uuid
from typing import Dict

import streamlit as st

from components.result_actions import render_actions
from components.result_cards import result_panel
from components.voice import voice_input
from config.constants import EXAMPLES, MAX_CHARS
from core.text_processor import clean_text
from utils.helpers import esc
from utils.ui import get_detector, get_storage, html, t
from utils.validators import validate_text


def _sync_text() -> None:
    st.session_state.detect_text = st.session_state.w_detect_text


def _clear() -> None:
    s = st.session_state
    s.detect_text = s.w_detect_text = ""
    s.last_result, s.detect_error, s.detect_source, s.voice_status = None, None, "text", ""


def _example() -> None:
    s = st.session_state
    s.detect_text = s.w_detect_text = random.choice(EXAMPLES)
    s.detect_error, s.detect_source = None, "text"


def analyze_and_save(text: str, source: str, user, *, source_url: str | None = None, title: str | None = None) -> Dict:
    """Run the detector and persist ONE record for ``user`` (idempotent per run id).  Returns the result dict."""
    result = get_detector().analyze(text)
    saved, pid = get_storage().save_detection(text, result, user_id=user.id, source=source, run_id=uuid.uuid4().hex, source_url=source_url, title=title)
    return {**result, "public_id": pid, "saved": saved, "source": source}


def run_analysis(text: str, source: str, user) -> None:
    s = st.session_state
    text = clean_text(text)
    err = validate_text(text)
    if err:
        s.detect_error, s.last_result = err, None
        return
    s.detect_error = None
    with st.spinner(t("det.analyzing")):
        s.last_result = analyze_and_save(text, source, user)
    s.detect_source = "text"
    st.rerun()


def render(user) -> None:
    s = st.session_state
    left, right = st.columns([1.7, 1], gap="medium")
    with left:
        with st.container(key="detect_card"):
            html(f'<p style="font-size:13px;color:var(--muted);margin-bottom:4px">{esc(t("det.intro"))}</p>')
            c_text, c_actions, c_voice = st.container(), st.container(), st.container()
            with c_voice:
                v = voice_input(lang=s.voice_lang, key="voice_cmp")
                if v and v.get("id") != s.voice_last_id:
                    s.voice_last_id = v["id"]
                    s.detect_text = s.w_detect_text = v["text"][:MAX_CHARS]
                    s.detect_source, s.detect_error = "voice", None
                st.caption(t("det.voice_note"))
            if "w_detect_text" not in s:
                s.w_detect_text = s.detect_text
            with c_text:
                st.text_area(t("det.title"), key="w_detect_text", height=220, max_chars=MAX_CHARS, on_change=_sync_text, label_visibility="collapsed", placeholder=t("det.placeholder"))
            current = s.w_detect_text
            with c_actions:
                a1, a2, a3, a4 = st.columns([1.5, 1, 1.35, 1.3], vertical_alignment="center")
                a1.markdown(f'<div class="vx"><span class="char-count">{len(current)} / {MAX_CHARS}</span></div>', unsafe_allow_html=True)
                a2.button("✕ " + t("common.clear"), key="btn_clear", on_click=_clear, use_container_width=True)
                a3.button("📋 " + t("common.example"), key="btn_example", on_click=_example, use_container_width=True)
                analyze = a4.button("🧠 " + t("common.analyze"), key="btn_analyze", type="primary", use_container_width=True)
            if analyze or s.pop("auto_analyze", False):
                run_analysis(current, s.detect_source, user)
            if s.detect_error:
                html(f'<div class="notice err">⚠ {esc(s.detect_error)}</div>')
    with right:
        r = s.last_result
        footer = ""
        if r:
            footer = (f'<div style="margin-top:12px;font-size:11px;color:var(--muted);font-family:var(--font-mono)">#{esc(r["public_id"])}</div>' if r.get("public_id")
                      else f'<div style="margin-top:12px;font-size:11px;color:var(--yellow)">⚠ {esc(t("msg.db_down"))}</div>')
        html(result_panel(r, footer))
        if r:
            render_actions(r.get("public_id"), user, "det")
            with st.expander("Detected signals & limitations"):
                for sig in r.get("signals", []):
                    st.markdown(f"**{sig['type'].replace('_', ' ').title()}** ({sig['weight']}): " + ", ".join(f"`{i}`" for i in sig["items"]))
                if not r.get("signals"):
                    st.caption("No linguistic signals were triggered.")
                st.caption(r.get("limitations", ""))
