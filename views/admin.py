"""Administrator page – access is verified against the database on every render (``require_admin``)."""
import streamlit as st

from auth.session import require_admin
from utils.helpers import esc, time_ago
from utils.ui import get_storage, html
from views._common import card_title
from components.result_cards import verdict_pill


def render(user) -> None:
    require_admin()                                   # re-checks is_admin in the DB; stops the page otherwise
    stg = get_storage()
    c1, c2 = st.columns(2)
    c1.metric("Registered users", stg.count_users())
    c2.metric("Legacy detection records (before accounts)", stg.legacy_count())
    tab_f, tab_l = st.tabs(["Feedback from all users", "Legacy records (read-only)"])
    with tab_f:
        rows = stg.admin_list_feedback(100)
        if not rows:
            st.info("No feedback yet.")
        for r in rows:
            html(f'<div class="src-card"><strong>{esc(r["feedback_type"])}</strong> · {esc(r["email"])} · #{esc(r["public_id"])} {verdict_pill(r["verdict"])}'
                 f'<div class="pub">{esc(r["preview"][:140])}</div>' + (f'<div style="margin-top:6px;font-size:13px">“{esc(r["comment"])}”</div>' if r["comment"] else "") + "</div>")
    with tab_l:
        st.caption("Records created before user accounts existed. They are not assigned to any user and cannot be seen by ordinary users.")
        for r in stg.legacy_list(50):
            html(f'<div class="src-card">#{esc(r["public_id"])} {verdict_pill(r["verdict"])} <span class="pub">{esc(time_ago(r["created_at_iso"]))}</span><div>{esc(r["preview"][:160])}</div></div>')
