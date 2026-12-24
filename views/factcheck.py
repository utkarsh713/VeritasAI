"""Fact Check Hub.  Three clearly separated evidence types – nothing is fabricated:
1) language-based estimate (heuristic/ML)  2) external fact-check evidence (real API only)  3) source credibility."""
import streamlit as st

from core import factcheck as fc
from core.news_engine import relative_time
from utils.helpers import esc
from utils.ui import get_news_engine, html, t
from views._common import card_title, empty
from views.analyzer import analyze_and_save

NO_KEY = ("External fact-check verification is <strong>unavailable</strong>: no <code>GOOGLE_FACTCHECK_API_KEY</code> is configured. "
          "No fact-check results are shown rather than inventing any. Use the trusted-source links below to search manually.")


def _run(query: str, user) -> None:
    s = st.session_state
    s.fc_query = query
    with st.spinner(t("common.loading")):
        s.fc_result = fc.search_claims(query, language="hi" if s.lang == "hi" else "en")
        s.fc_news = get_news_engine().search(query, country=s.news_country)
    s.fc_analysis = None


def _analyze_claim(user) -> None:
    s = st.session_state
    s.fc_analysis = analyze_and_save(s.fc_query, "text", user)
    s.last_result = s.fc_analysis


def render(user) -> None:
    s = st.session_state
    with st.container(key="card_fc_search"):
        card_title("✅", t("nav.factcheck"))
        html('<p style="font-size:13px;color:var(--muted)">Search a claim or news topic. VeritasAI shows three separate kinds of information: a language-based estimate, '
             'real external fact-check evidence (when an API key is configured), and the credibility category of each source.</p>')
        with st.form("fc_form", border=False):
            c1, c2 = st.columns([5, 1.3], vertical_alignment="center")
            q = c1.text_input("Claim or topic", key="fc_input", value=s.fc_query, placeholder="e.g. 5G towers cause illness", label_visibility="collapsed", max_chars=300)
            go = c2.form_submit_button("🔎 " + t("common.search"), type="primary", use_container_width=True)
        if go:
            if len(q.strip()) < 3:
                html('<div class="notice err">⚠ Please enter at least 3 characters.</div>')
            else:
                _run(q.strip(), user)
    res = s.get("fc_result")
    if not s.fc_query or res is None:
        return
    query = s.fc_query
    html(f'<div class="fc-section">1 · Language-based estimate <span class="badge info">heuristic / ML — not evidence</span></div>')
    with st.container(key="card_fc_1"):
        if s.get("fc_analysis"):
            a = s.fc_analysis
            badge = {"FAKE": "bad", "SUSPICIOUS": "warn", "REAL": "ok"}[a["verdict"]]
            html(f'<div class="kv"><span>Verdict</span><span class="badge {badge}">{esc(t("verdict." + a["verdict"]))}</span></div><div class="kv"><span>Risk score</span><span>{a["fake_probability"]}%</span></div>'
                 f'<div class="kv"><span>Method</span><span>{"Trained model + heuristics" if a["score_type"] == "hybrid" else "HEURISTIC RISK SCORE – NOT A TRAINED MODEL"}</span></div>'
                 '<div class="warn-strip">This estimates how the <em>wording</em> looks. It says nothing about whether the claim is true — see the external evidence below.</div>')
            if a.get("reliability") == "unsupported":
                html(f'<div class="warn-strip">🌐 {esc(a.get("language_warning", ""))}</div>')
        else:
            st.caption("Optional: estimate the language risk of this claim text (saved to your history).")
            st.button("🧠 Analyze this claim's wording", key="fc_analyze", on_click=_analyze_claim, args=(user,))
    html('<div class="fc-section">2 · External fact-check evidence <span class="badge info">real fact-checkers</span></div>')
    with st.container(key="card_fc_2"):
        if not res.available and res.error == "no_key":
            html(f'<div class="notice warn">ℹ️ {NO_KEY}</div>')
        elif not res.available:
            html(f'<div class="notice err">⚠ The fact-check service could not be reached ({esc(res.error)}). No results are shown.</div>')
        elif res.error == "too_short":
            html('<div class="notice err">⚠ Query too short.</div>')
        elif not res.claims:
            html('<div class="notice info">No published fact-checks were found for this query. That does not mean the claim is true or false.</div>')
        else:
            for c in res.claims:
                html(f"""<div class="src-card"><a href="{esc(c['url'])}" target="_blank" rel="noopener noreferrer">{esc(c['title'])}</a>
                <div class="pub"><strong>{esc(c['publisher'])}</strong> · <span class="badge info">{esc(c['credibility'])}</span>
                {' · reviewed ' + esc(c['review_date']) if c['review_date'] else ''}</div>
                <div style="margin-top:8px;font-size:13px">Claim: “{esc(c['claim'])}”{' — ' + esc(c['claimant']) if c['claimant'] else ''}</div>
                <div style="margin-top:6px"><span class="badge warn">Rating: {esc(c['rating'] or 'n/a')}</span></div></div>""")
    html('<div class="fc-section">3 · Source credibility & trusted links <span class="badge info">orientation only</span></div>')
    with st.container(key="card_fc_3"):
        news = s.get("fc_news")
        if news is not None:
            card_title("📰", "Related news coverage")
            if news.articles:
                for a in news.articles[:6]:
                    info = fc.source_info(a.get("url") or a.get("source", ""))
                    html(f'<div class="src-card"><a href="{esc(a.get("url") or "#")}" target="_blank" rel="noopener noreferrer">{esc(a["title"])}</a>'
                         f'<div class="pub">{esc(a.get("source", ""))} · <span class="badge {"ok" if info["category"] != "Unrated source" else "warn"}">{esc(info["category"])}</span>'
                         f' · {esc(relative_time(a.get("publishedAt") or "")) if a.get("publishedAt") else ""}</div></div>')
            else:
                empty("📰", "No matching live headlines (offline, or none found).")
            for n in news.notes:
                st.caption("ℹ " + n)
        card_title("🔗", "Search trusted fact-checkers")
        links = "".join(f'<a class="badge info" style="margin:3px;text-decoration:none" href="{esc(l["url"])}" target="_blank" rel="noopener noreferrer">{esc(l["name"])} ↗</a>' for l in fc.site_search_links(query))
        html(f'<div>{links}</div><div style="font-size:11.5px;color:var(--muted);margin-top:10px">{esc(fc.CREDIBILITY_NOTE)}</div>')
