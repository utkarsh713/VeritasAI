"""Public landing page (marketing).  Nothing here touches user data."""
import streamlit as st

from components.particles import render_particles
from utils.helpers import esc
from utils.i18n import LANGS
from utils.ui import goto, html, t

FEATURES = [
    ("🎯", "Language-risk detection", "Deterministic NLP analysis of sensational wording, emotional language, ALL-CAPS, absolute claims, and missing attribution — with a clear FAKE / SUSPICIOUS / REAL verdict."),
    ("🧠", "Optional trained model", "Train a TF-IDF + Logistic Regression model on your own labelled dataset. Metrics are measured, never invented."),
    ("🔗", "Safe URL analyzer", "Paste an article link. Private networks, localhost and redirect tricks are blocked before anything is fetched."),
    ("🖼️", "Image analyzer (OCR)", "Upload a screenshot of a news post, review the extracted text, then analyze it. Images are never stored."),
    ("✅", "Fact Check Hub", "Search real fact-check publications (with a Google Fact Check API key) and jump to trusted fact-checkers."),
    ("📡", "Live news", "Genuine headlines via NewsAPI or public RSS feeds. Sample data is always labelled — never passed off as live."),
    ("📊", "Personal analytics", "Your own detection history, trends, risk and sentiment charts — private to your account."),
    ("📄", "PDF reports & VERA", "Download a branded report for any result, and ask VERA, the built-in assistant, to explain it."),
]
STEPS = [("Paste or upload", "Text, a URL, a news card, a voice dictation or a screenshot."),
         ("Analyze", "Language patterns are scored; a trained model joins in if you have one."),
         ("Understand", "See the verdict, red flags, plain-language reasons and next steps."),
         ("Verify", "Cross-check with fact-checkers and trusted outlets before you share.")]
WHY = [("<b>Honest by design.</b> A REAL verdict never means “verified true”. Heuristic scores are labelled as heuristics.", ""),
       ("<b>Private.</b> Your history, bookmarks and feedback are tied to your account and enforced in the database.", ""),
       ("<b>Transparent.</b> Every flag shows the words and patterns behind it — no black box.", ""),
       ("<b>Secure.</b> bcrypt passwords, SSRF-hardened fetching, escaped output, upload validation.", "")]


def _set_lang() -> None:
    st.session_state.lang = st.session_state.pub_lang


def render() -> None:
    s = st.session_state
    render_particles()
    with st.container(key="landnav"):
        c1, c2, c3, c4 = st.columns([3, 1.1, 1, 1.3], vertical_alignment="center")
        c1.markdown('<div class="vx"><div class="side-brand"><div class="logo-icon">🔍</div><div class="bt">Veritas<span>AI</span></div></div></div>', unsafe_allow_html=True)
        c2.selectbox("Language", list(LANGS), format_func=lambda k: LANGS[k], key="pub_lang", index=list(LANGS).index(s.lang), on_change=_set_lang, label_visibility="collapsed")
        c3.button(t("land.cta_login"), key="nav_login", on_click=lambda: s.update(auth_view="login"), use_container_width=True)
        c4.button(t("land.cta_register"), key="nav_register", type="primary", on_click=lambda: s.update(auth_view="register"), use_container_width=True)
    html(f"""<section class="land-hero"><div class="land-pill">AI-POWERED NEWS VERIFICATION</div>
      <h1><em>{esc(t("land.tagline"))}</em></h1>
      <p>VeritasAI helps you judge the news you read. It analyzes the language of an article, spots manipulation patterns, links you to trusted fact-checkers
      and keeps a private history — so you can slow down and verify before you share.</p></section>""")
    with st.container(key="landcta"):
        a, b = st.columns(2)
        a.button("🚀 " + t("land.cta_register"), key="hero_register", type="primary", on_click=lambda: s.update(auth_view="register"), use_container_width=True)
        b.button(t("land.cta_login"), key="hero_login", on_click=lambda: s.update(auth_view="login"), use_container_width=True)
    feats = "".join(f'<div class="feat"><div class="ic">{i}</div><h3>{esc(h)}</h3><p>{esc(p)}</p></div>' for i, h, p in FEATURES)
    html(f'<section class="land-section"><h2>Everything you need to verify</h2><div class="lead">One workspace for detecting, checking and tracking.</div><div class="feat-grid">{feats}</div></section>')
    steps = "".join(f'<div class="step"><div class="n">{n}</div><h3>{esc(h)}</h3><p>{esc(p)}</p></div>' for n, (h, p) in enumerate(STEPS, 1))
    html(f'<section class="land-section"><h2>How it works</h2><div class="lead">From suspicious post to informed decision in four steps.</div><div class="steps">{steps}</div></section>')
    why = "".join(f"<div>{w}</div>" for w, _ in WHY)
    html(f'<section class="land-section"><h2>Why VeritasAI</h2><div class="lead">Built to inform your judgement — not to replace it.</div><div class="why">{why}</div></section>')
    html("""<div class="land-foot"><strong>VeritasAI</strong> — Verify. Analyze. Trust.<br>
      VeritasAI estimates risk from language patterns. A REAL verdict is not proof that an article is accurate; a FAKE verdict is not proof that it is false.
      Always verify with multiple trusted sources.<br>© 2026 VeritasAI</div>""")
