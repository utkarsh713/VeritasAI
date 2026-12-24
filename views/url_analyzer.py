"""URL article analyzer (security checks live in core/url_extractor.py – unchanged)."""
import streamlit as st

from components.result_actions import render_actions
from components.result_cards import explanation_card, flags_card, metrics_card, reliability_strip
from core.url_extractor import ExtractionError, fetch_article
from utils.helpers import esc, truncate
from utils.ui import goto, html, t
from views.analyzer import analyze_and_save


def _analyze(url: str, user) -> None:
    s = st.session_state
    s.url_error, s.url_result = None, None
    try:
        with st.spinner(t("common.loading")):
            art = fetch_article(url)
            result = analyze_and_save(art.text, "url", user, source_url=art.final_url, title=art.title)
        s.url_result = {"article": art, "result": result}
        s.last_result = result
    except ExtractionError as e:
        s.url_error = (e.kind, e.message)
    except Exception:
        import logging
        logging.getLogger(__name__).exception("URL analysis failed")
        s.url_error = ("error", "Something went wrong while analyzing that page. Please try a different URL.")


def _send_to_detector() -> None:
    s = st.session_state
    art = s.url_result["article"]
    s.detect_text, s.w_detect_text, s.detect_source = art.text, art.text, "text"
    goto("detect")


def render(user) -> None:
    s = st.session_state
    with st.container(key="url_card"):
        html('<p style="font-size:13px;color:var(--muted);margin-bottom:4px">Paste a news article URL — VeritasAI extracts the article text and analyzes it. '
             'Private/internal addresses are blocked for safety.</p>')
        with st.form("url_form", border=False):
            c1, c2 = st.columns([5, 1.4], vertical_alignment="center")
            url = c1.text_input("Article URL", key="url_input", value=s.url_value, placeholder="https://example.com/news-article", label_visibility="collapsed")
            go = c2.form_submit_button("🔍 " + t("common.analyze"), type="primary", use_container_width=True)
        if go:
            s.url_value = url
            _analyze(url, user)
            st.rerun()
        if s.url_error:
            kind, msg = s.url_error
            icon = {"blocked": "🛡️", "paywall": "🔒", "timeout": "⏱️", "empty": "📭"}.get(kind, "⚠")
            html(f'<div class="notice err" style="margin-top:16px">{icon} {esc(msg)}</div>')
        elif s.url_result:
            art, r = s.url_result["article"], s.url_result["result"]
            col = {"FAKE": "var(--red)", "SUSPICIOUS": "var(--yellow)", "REAL": "var(--green)"}[r["verdict"]]
            trunc = f' (analysed the first {len(art.text):,} characters of {art.total_words:,} words)' if art.truncated else ""
            chip = "TRAINED MODEL + HEURISTICS" if r["score_type"] == "hybrid" else "HEURISTIC RISK SCORE – NOT A TRAINED MODEL"
            html(f"""<div class="card" style="background:rgba(0,0,0,0.2);margin-top:20px"><div class="card-body">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;flex-wrap:wrap;gap:12px">
              <div><div style="font-size:12px;color:var(--muted);margin-bottom:4px">URL ANALYSIS RESULT</div>
              <div style="font-size:12px;color:var(--muted);font-family:var(--font-mono);word-break:break-all">{esc(art.final_url)}</div>
              <div style="font-size:15px;font-weight:700;margin-top:6px">{esc(art.title) or esc(art.site)}</div></div>
              <div style="text-align:right"><div style="font-family:var(--font-display);font-size:28px;font-weight:900;color:{col}">{esc(t("verdict." + r["verdict"]))}</div>
              <div style="font-size:13px;color:var(--muted)">{r["confidence"]}% {esc(t("res.confidence")).lower()}</div><span class="score-chip {'model' if r['score_type']=='hybrid' else ''}">{chip}</span></div></div>
            {reliability_strip(r)}
            <div style="padding:12px;background:rgba(0,0,0,0.2);border-radius:8px;font-size:13px;color:var(--muted);margin:12px 0;line-height:1.6">
              <strong style="color:var(--text)">Extracted Content Preview:</strong>{esc(trunc)}<br>{esc(truncate(art.text, 500))}</div>
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px">{metrics_card(r)}{flags_card(r) or ""}</div>
            <div style="margin-top:12px">{explanation_card(r)}</div></div></div>""")
            render_actions(r.get("public_id"), user, "url")
            st.button("↗ Open text in News Detector", key="url_to_detector", on_click=_send_to_detector)
