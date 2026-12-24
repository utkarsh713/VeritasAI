"""About / methodology / limitations – shown in the footer expander."""
import streamlit as st

from utils.ui import get_chatbot, get_detector, get_news_engine, get_storage


def render() -> None:
    det, stg = get_detector(), get_storage()
    st.markdown("""
**How VeritasAI works**

1. **Language analysis (NLP)** – sensational/emotional wording, ALL-CAPS and punctuation, absolute claims, known misinformation patterns, attribution and credibility cues.
2. **Optional trained model** – TF-IDF + Logistic Regression, used *only* when you have trained one on a labelled dataset (`scripts/train_model.py`).
3. **Verdict** – `FAKE` (risk ≥ 55 %), `SUSPICIOUS` (≥ 30 %), otherwise `REAL`.

**Limitations.** The score estimates *risk from writing style*; it cannot check facts. Satire, opinion pieces and breaking news can be mis-scored, and carefully written disinformation can pass.
A `REAL` verdict is **never proof** an article is accurate. Always cross-check with trusted outlets and fact-checkers.
""")
    stg_s = stg.status
    st.caption(f"Database: {stg_s.label} ({stg_s.target or 'n/a'}) · Detector: {'hybrid' if det.ml.available else 'heuristic'} · "
               f"News: {'NewsAPI' if get_news_engine().s.has_news_api else 'RSS/sample'} · VERA: {'online' if get_chatbot().online_available else 'offline'}")
