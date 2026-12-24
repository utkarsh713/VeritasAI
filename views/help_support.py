"""Help & Support."""
import streamlit as st

from config.constants import TRUSTED_FACT_CHECKERS
from config.settings import get_settings
from utils.helpers import esc
from utils.ui import html, t
from views._common import card_title

FAQ = [
    ("How does VeritasAI decide FAKE / SUSPICIOUS / REAL?",
     "It scores language patterns (sensational words, emotional wording, ALL-CAPS, exclamation marks, absolute claims, missing attribution) and subtracts credibility cues "
     "(named sources, institutions). Score ≥ 55 % → FAKE, ≥ 30 % → SUSPICIOUS, otherwise REAL. The score is always kept between 5 % and 95 %."),
    ("What does “HEURISTIC RISK SCORE – NOT A TRAINED MODEL” mean?",
     "No machine-learning model is loaded, so the result comes purely from transparent language rules. If you train a model (README → Training), results switch to Hybrid mode and the Dashboard shows its measured metrics."),
    ("Does REAL mean the article is true?", "No. REAL only means no strong misinformation *language* indicators were found. Always verify with trusted sources. FAKE likewise is not proof of falsehood."),
    ("Does it work for Hindi?", "The interface can be switched to Hindi, but the detector and ML model understand English patterns only. Hindi text is flagged as “unreliable”."),
    ("Why is Live News showing SAMPLE data?", "No live source could be reached. Add a NEWS_API_KEY to .env or check your internet connection. Sample data is never used for the ticker or alerts."),
    ("Image Analyzer says no OCR engine is installed.", "Install Tesseract OCR (Windows: UB Mannheim installer), then set TESSERACT_CMD in .env if it is not on PATH. See README → Image Analyzer."),
    ("The app says MySQL is unavailable.", "Start MySQL, check DB_HOST / DB_PORT / DB_USER / DB_PASSWORD in .env, then press “Retry database connection”. Meanwhile data goes to a local SQLite file."),
    ("Who can see my history?", "Only you (and the server administrator through the database). Every query is filtered by your account id."),
    ("How do I reset my password?", "Use “Forgot password?” on the login page. See README → Password reset for e-mail / development-mode behaviour."),
]


def render(user) -> None:
    with st.container(key="card_help_faq"):
        card_title("❓", t("help.title"))
        for q, a in FAQ:
            with st.expander(q):
                st.markdown(a)
    with st.container(key="card_help_links"):
        card_title("🔗", "Trusted fact-checking resources")
        html("".join(f'<a class="badge info" style="margin:3px;text-decoration:none" href="{esc(u)}" target="_blank" rel="noopener noreferrer">{esc(n)} ↗</a>' for n, u in TRUSTED_FACT_CHECKERS))
        cfg = get_settings()
        html(f'<div style="margin-top:14px;font-size:13px;color:var(--muted)">Support contact: {esc(cfg.support_email) if cfg.support_email else "not configured (set SUPPORT_EMAIL in .env)"}</div>')
