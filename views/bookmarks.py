"""Bookmarks – the user's saved detections."""
import streamlit as st

from components.result_actions import render_actions
from utils.helpers import esc, time_ago
from utils.ui import get_storage, html, t
from components.result_cards import result_panel, row_to_result, verdict_pill
from views._common import empty

PAGE = 10


def _remove(pid: str, uid: int) -> None:
    get_storage().remove_bookmark(pid, user_id=uid)
    s = st.session_state
    if s.get("bm_selected") == pid:
        s.bm_selected = None
    s.flash_toast = t("bm.removed")


def render(user) -> None:
    s, stg, uid = st.session_state, get_storage(), user.id
    if s.get("flash_toast"):
        st.toast(s.pop("flash_toast"))
    st.text_input(t("common.search"), key="bm_search", placeholder="🔎 " + t("common.search"), on_change=lambda: s.update(bm_page=1))
    total = stg.count_bookmarks(user_id=uid, search=s.bm_search)
    pages = max(1, -(-total // PAGE))
    s.bm_page = min(max(1, s.bm_page), pages)
    rows = stg.list_bookmarks(user_id=uid, search=s.bm_search, limit=PAGE, offset=(s.bm_page - 1) * PAGE)
    if not rows:
        empty("🔖", t("bm.empty"))
        return
    for r in rows:
        with st.container(key=f"card_bm_{r['public_id']}"):
            html(f'<div style="display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap"><div style="flex:1 1 320px;min-width:0">'
                 f'<div style="font-size:13.5px;font-weight:500;line-height:1.4">{esc(r["title"] or r["preview"][:140])}</div>'
                 f'<div style="font-size:11px;color:var(--muted);margin-top:4px">#{esc(r["public_id"])} · {esc(r["source"])} · saved {esc(time_ago(r["bookmarked_at"].strftime("%Y-%m-%dT%H:%M:%SZ")))}</div></div>'
                 f'<div>{verdict_pill(r["verdict"])} <span class="badge info">{r["fake_probability"]}%</span></div></div>')
            b1, b2, _ = st.columns([1, 1.2, 3])
            b1.button("👁 " + t("common.open"), key=f"bm_open_{r['public_id']}", on_click=lambda p=r["public_id"]: s.update(bm_selected=p), use_container_width=True)
            b2.button("★ " + t("common.remove_bookmark"), key=f"bm_rm_{r['public_id']}", on_click=_remove, args=(r["public_id"], uid), use_container_width=True)
    p1, p2, p3 = st.columns([1, 2, 1], vertical_alignment="center")
    p1.button("← " + t("common.prev"), key="bm_prev", disabled=s.bm_page <= 1, on_click=lambda: s.update(bm_page=s.bm_page - 1))
    p2.markdown(f'<div class="vx"><div class="page-info">Page {s.bm_page} / {pages} · {total}</div></div>', unsafe_allow_html=True)
    p3.button(t("common.next") + " →", key="bm_next", disabled=s.bm_page >= pages, on_click=lambda: s.update(bm_page=s.bm_page + 1))
    sel = s.get("bm_selected")
    if sel:
        d = stg.get_detection(sel, user_id=uid)
        if d:
            st.divider()
            html(result_panel(row_to_result(d)))
            with st.expander("Full analysed text"):
                st.text(d["article_text"])
            render_actions(sel, user, f"bk_{sel}")
