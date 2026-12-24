"""Actions under a saved detection: bookmark, PDF report, feedback.  All DB calls are scoped to the logged-in user."""
import streamlit as st

from utils.helpers import esc
from utils.report_generator import build_report
from utils.ui import get_storage, html, t


def _toggle_bm(public_id: str, uid: int, is_bm: bool) -> None:
    stg = get_storage()
    ok = stg.remove_bookmark(public_id, user_id=uid) if is_bm else stg.add_bookmark(public_id, user_id=uid)
    st.session_state.flash_toast = (t("bm.removed") if is_bm else t("bm.saved")) if ok else t("msg.not_found")


def _save_feedback(public_id: str, uid: int, prefix: str) -> None:
    ftype = st.session_state.get(f"{prefix}_fb_type")
    if not ftype:
        return
    ok = get_storage().add_feedback(public_id, ftype, st.session_state.get(f"{prefix}_fb_comment"), user_id=uid)
    st.session_state.flash_toast = t("fb.thanks") if ok else t("msg.not_found")
    st.session_state[f"{prefix}_fb_comment"] = ""


def render_actions(public_id: str, user, prefix: str) -> None:
    """``prefix`` makes widget keys unique when several results are shown on one page."""
    if not public_id:
        return
    stg = get_storage()
    uid = user.id
    if st.session_state.get("flash_toast"):
        st.toast(st.session_state.pop("flash_toast"))
    is_bm = public_id in stg.bookmarked_ids([public_id], user_id=uid)
    c1, c2 = st.columns(2)
    c1.button(("★ " + t("common.remove_bookmark")) if is_bm else ("☆ " + t("common.bookmark")), key=f"{prefix}_bm", on_click=_toggle_bm,
              args=(public_id, uid, is_bm), use_container_width=True)
    detail = stg.get_detection(public_id, user_id=uid)
    if detail:
        cache = st.session_state.setdefault("pdf_cache", {})
        if cache.get("id") != public_id:
            cache.clear()
            cache.update(id=public_id, data=build_report(detail, user_name=user.full_name))
        c2.download_button("📄 " + t("common.download_pdf"), data=cache["data"], file_name=f"veritasai_report_{public_id}.pdf", mime="application/pdf",
                           key=f"{prefix}_pdf", use_container_width=True)
    with st.expander(t("fb.title")):
        prev = stg.list_feedback(public_id, user_id=uid)
        if prev:
            html('<div class="notice ok">' + "<br>".join(f'✅ {esc(p["feedback_type"])}' + (f' — {esc(p["comment"])}' if p["comment"] else "") for p in prev[:3]) + "</div>")
        st.radio(t("fb.title"), ["correct", "incorrect", "report"], key=f"{prefix}_fb_type", horizontal=True, label_visibility="collapsed",
                 format_func=lambda k: {"correct": t("fb.correct"), "incorrect": t("fb.incorrect"), "report": t("fb.report")}[k])
        st.text_input(t("fb.comment"), key=f"{prefix}_fb_comment", max_chars=500)
        st.button(t("fb.send"), key=f"{prefix}_fb_send", on_click=_save_feedback, args=(public_id, uid, prefix))
