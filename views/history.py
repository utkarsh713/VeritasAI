"""My History – personal, searchable, filterable detection history."""
import csv
import io

import streamlit as st

from components.result_actions import render_actions
from components.result_cards import explanation_card, flags_card, metrics_card, result_panel, row_to_result, verdict_badge, verdict_pill
from utils.helpers import esc, time_ago
from utils.ui import get_storage, html, t

PAGE_SIZE = 15


def _reset_page() -> None:
    st.session_state.hist_page = 1


def _csv(rows) -> str:
    buf = io.StringIO()
    cols = ["public_id", "created_at_iso", "source", "verdict", "confidence", "fake_probability", "real_probability", "risk_level", "word_count",
            "sentiment", "topic", "score_type", "preview"]
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({c: ("'" + str(r[c]) if c == "preview" and str(r[c])[:1] in "=+-@" else r[c]) for c in cols})   # CSV-injection safe
    return buf.getvalue()


def _do_clear(uid: int) -> None:
    n = get_storage().clear_user_history(user_id=uid)
    s = st.session_state
    s.hist_confirm_clear, s.hist_selected, s.last_result, s.hist_notice = False, None, None, f"Deleted {n} record(s)."


def _delete_one(pid: str, uid: int) -> None:
    ok = get_storage().delete_detection(pid, user_id=uid)
    s = st.session_state
    s.hist_del, s.hist_notice = None, t("msg.deleted") if ok else t("msg.not_found")
    if s.get("last_result") and s.last_result.get("public_id") == pid:
        s.last_result = None


def render(user) -> None:
    s = st.session_state
    stg = get_storage()
    uid = user.id
    if not stg.ok:
        html('<div class="notice err">🗄️ ' + esc(t("msg.db_down")) + "</div>")
        return
    if s.get("hist_notice"):
        html(f'<div class="notice ok">✅ {esc(s.pop("hist_notice"))}</div>')
    with st.container(key="hist_card"):
        f1, f2, f3, f4, f5 = st.columns([2.6, 1.2, 1.2, 1.2, 1.3], vertical_alignment="bottom")
        f1.text_input(t("hist.search"), key="hist_search", placeholder="🔎 " + t("hist.search"), on_change=_reset_page)
        f2.selectbox(t("hist.verdict"), ["ALL", "FAKE", "SUSPICIOUS", "REAL"], key="hist_verdict", on_change=_reset_page, format_func=lambda v: t("common.all") if v == "ALL" else t(f"verdict.{v}"))
        f3.date_input(t("hist.from"), value=None, key="hist_from", on_change=_reset_page)
        f4.date_input(t("hist.to"), value=None, key="hist_to", on_change=_reset_page)
        f5.selectbox(t("hist.sort"), ["newest", "oldest"], key="hist_sort", on_change=_reset_page, format_func=lambda k: t("hist.newest" if k == "newest" else "hist.oldest"))
        flt = dict(search=s.hist_search, verdict=s.hist_verdict, date_from=s.hist_from, date_to=s.hist_to)
        total_all = stg.count_detections(user_id=uid)
        total = stg.count_detections(user_id=uid, **flt)
        pages = max(1, -(-total // PAGE_SIZE))
        s.hist_page = min(max(1, s.hist_page), pages)
        rows = stg.list_detections(user_id=uid, limit=PAGE_SIZE, offset=(s.hist_page - 1) * PAGE_SIZE, newest_first=s.hist_sort == "newest", **flt)
        if rows:
            body = "".join(f"""<tr><td style="font-family:var(--font-mono);font-size:11px;color:var(--muted)">#{esc(r["public_id"])}</td>
              <td style="max-width:320px;font-size:13px">{esc(r["preview"][:140])}</td><td>{verdict_pill(r["verdict"])}</td>
              <td style="font-family:var(--font-mono)">{r["fake_probability"]}%</td><td style="color:var(--muted);font-size:12px">{esc(r["source"])}</td>
              <td style="font-size:11px;color:var(--muted)">{esc(time_ago(r["created_at_iso"]))}</td></tr>""" for r in rows)
        else:
            body = f'<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:40px">{esc(t("hist.none") if total_all else t("hist.first"))}</td></tr>'
        html(f"""<div class="card" style="background:rgba(0,0,0,0.12)"><div style="overflow-x:auto"><table class="history-table"><thead><tr><th>ID</th><th>PREVIEW</th>
          <th>VERDICT</th><th>RISK</th><th>SOURCE</th><th>TIME</th></tr></thead><tbody>{body}</tbody></table></div></div>""")
        p1, p2, p3 = st.columns([1, 2, 1], vertical_alignment="center")
        p1.button("← " + t("common.prev"), key="hist_prev", disabled=s.hist_page <= 1, on_click=lambda: s.update(hist_page=s.hist_page - 1))
        p2.markdown(f'<div class="vx"><div class="page-info">Page {s.hist_page} / {pages} · {total:,}</div></div>', unsafe_allow_html=True)
        p3.button(t("common.next") + " →", key="hist_next", disabled=s.hist_page >= pages, on_click=lambda: s.update(hist_page=s.hist_page + 1))

        if rows:
            ids = [r["public_id"] for r in rows]
            sel = st.selectbox(t("common.details"), ["—"] + ids, key="hist_selected_box",
                               format_func=lambda i: "…" if i == "—" else f"#{i} — " + next(r["preview"][:60] for r in rows if r["public_id"] == i))
            if sel != "—":
                d = stg.get_detection(sel, user_id=uid)           # ownership enforced in SQL
                if d:
                    r = row_to_result(d)
                    html(f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;margin-top:8px"><div>{verdict_badge(r)}</div><div>{metrics_card(r)}</div></div>'
                         f'<div style="margin-top:14px">{flags_card(r)}</div><div style="margin-top:14px">{explanation_card(r)}</div>')
                    with st.expander("Full analysed text"):
                        st.text(d["article_text"])
                    st.caption(f'{d["created_at_iso"]} UTC · {d["source"]} · risk {d["risk_level"]} · {d["model_version"]}' + (f' · {d["source_url"]}' if d.get("source_url") else ""))
                    render_actions(sel, user, f"h_{sel}")
                    if s.get("hist_del") == sel:
                        html('<div class="notice err">⚠ Delete this record permanently?</div>')
                        c1, c2, _ = st.columns([1.4, 1, 3])
                        c1.button("Yes, delete", key="hist_del_yes", type="primary", on_click=_delete_one, args=(sel, uid))
                        c2.button(t("common.cancel"), key="hist_del_no", on_click=lambda: s.update(hist_del=None))
                    else:
                        st.button("🗑 " + t("common.delete"), key=f"hist_del_{sel}", on_click=lambda p=sel: s.update(hist_del=p))
        st.divider()
        b1, b2, _ = st.columns([1.4, 1.8, 2.5], vertical_alignment="center")
        if total_all:
            b1.download_button("⬇ " + t("common.export_csv"), data=_csv(stg.export_rows(user_id=uid, newest_first=s.hist_sort == "newest", **flt)),
                               file_name="veritasai_history.csv", mime="text/csv", key="hist_export")
            if not s.hist_confirm_clear:
                b2.button("🗑 " + t("hist.clear_all"), key="hist_clear", on_click=lambda: s.update(hist_confirm_clear=True))
        if s.hist_confirm_clear:
            html(f'<div class="notice err">⚠ {esc(t("hist.confirm", n=f"{total_all:,}"))}</div>')
            c1, c2, _ = st.columns([1.6, 1, 3])
            c1.button("Yes, delete everything", key="hist_clear_yes", type="primary", on_click=_do_clear, args=(uid,))
            c2.button(t("common.cancel"), key="hist_clear_no", on_click=lambda: s.update(hist_confirm_clear=False))
