"""Authenticated personal dashboard.  Every number comes from the logged-in user's own records."""
import streamlit as st

from components import charts
from components.result_cards import verdict_pill
from core.news_engine import relative_time
from views._common import card_title, chart_card, empty
from utils.helpers import esc, fmt_int, time_ago
from utils.ui import fetch_news, get_detector, get_storage, goto, html, t


def render(user) -> None:
    _dashboard(user)


@st.fragment(run_every=60)
def _dashboard(user) -> None:
    stg, det = get_storage(), get_detector()
    uid = user.id
    if not stg.ok:
        html(f'<div class="notice err">🗄️ {esc(t("msg.db_down"))}</div>')
    s = stg.summary(user_id=uid)
    total = s["total"]
    avg = f'{s["avg_fake_probability"]:.1f}%' if s["avg_fake_probability"] is not None else "–"
    if total == 0:
        html(f'<div class="notice info">👋 {esc(t("dash.empty_new"))}</div>')
    html(f"""<div class="stats-grid">
      <div class="stat-card"><div class="stat-icon">🔍</div><span class="stat-number">{fmt_int(total)}</span><div class="stat-label">{esc(t("dash.total"))}</div></div>
      <div class="stat-card green-top"><div class="stat-icon">✅</div><span class="stat-number green">{fmt_int(s["real"])}</span><div class="stat-label">{esc(t("dash.real"))}*</div></div>
      <div class="stat-card red-top"><div class="stat-icon">🚨</div><span class="stat-number red">{fmt_int(s["fake"])}</span><div class="stat-label">{esc(t("dash.fake"))}</div></div>
      <div class="stat-card yellow-top"><div class="stat-icon">⚠️</div><span class="stat-number yellow">{fmt_int(s["suspicious"])}</span><div class="stat-label">{esc(t("dash.suspicious"))}</div></div>
      <div class="stat-card"><div class="stat-icon">🎯</div><span class="stat-number">{avg}</span><div class="stat-label">{esc(t("dash.avg_risk"))}</div></div></div>
      <div style="font-size:11px;color:var(--muted);margin:-12px 0 16px">*{esc(t("dash.real_note"))}</div>""")

    lbls = ((t("verdict.REAL"), t("verdict.SUSPICIOUS"), t("verdict.FAKE")))
    c1, c2 = st.columns(2)
    with c1:
        chart_card("d_dist", "🍩", t("dash.real_vs_fake"), charts.distribution_donut(s["real"], s["fake"], s["suspicious"], lbls), total > 0)
    with c2:
        chart_card("d_trend", "📈", t("dash.activity"), charts.trend_line(stg.daily_counts(7, user_id=uid)), total > 0)
    c3, c4 = st.columns(2)
    with c3:
        cats = stg.category_counts(user_id=uid)
        chart_card("d_cat", "🏷️", t("dash.categories"), charts.category_bar(cats), bool(cats))
    with c4:
        chart_card("d_risk", "🛡️", t("dash.risk"), charts.risk_bar(stg.risk_counts(user_id=uid)), total > 0)

    r1, r2 = st.columns(2)
    with r1, st.container(key="card_d_recent"):
        card_title("🕘", t("dash.recent"))
        recent = stg.recent(5, user_id=uid)
        if recent:
            rows = "".join(f'<div class="trending-item"><div class="trending-rank">#{esc(r["public_id"][:4])}</div><div class="trending-name" style="font-size:12.5px;font-weight:500">'
                           f'{esc(r["preview"][:70])}</div>{verdict_pill(r["verdict"])}<div class="trending-count">{esc(time_ago(r["created_at_iso"]))}</div></div>' for r in recent)
            html(f'<div class="trending-list">{rows}</div>')
        else:
            empty("🕒", t("common.empty"))
    with r2, st.container(key="card_d_trend_topics"):
        card_title("🔥", t("dash.trending"))
        tr = stg.trending(7, 5, user_id=uid)
        if tr:
            rows = "".join(f'<div class="trending-item"><div class="trending-rank">#{i}</div><div class="trending-name">{esc(x["topic"])}</div><div class="trending-count">{fmt_int(x["count"])}</div>'
                           f'<div class="trending-arrow {x["trend"]}">{"↑" if x["trend"] == "up" else "↓" if x["trend"] == "down" else "→"}</div></div>' for i, x in enumerate(tr, 1))
            html(f'<div class="trending-list">{rows}</div>')
        else:
            empty("📈", t("common.empty"))

    n1, n2 = st.columns([1.3, 1])
    with n1, st.container(key="card_d_news"):
        card_title("📡", t("dash.latest_news"))
        news = fetch_news("general", st.session_state.news_country)
        if news.live:
            rows = "".join(f'<a class="mini-news" href="{esc(a.get("url") or "#")}" target="_blank" rel="noopener noreferrer"><div class="t">{esc(a["title"])}</div>'
                           f'<div class="m">{esc(a.get("source", ""))} · {esc(relative_time(a.get("publishedAt") or ""))}</div></a>' for a in news.articles[:4])
            html(rows)
        else:
            html('<div class="notice warn">⚠ Live headlines are unavailable (offline or no feed reachable). Sample data is never shown here as live news.</div>')
        st.button("📰 " + t("nav.news"), key="dash_more_news", on_click=goto, args=("news",))
    with n2:
        with st.container(key="card_d_status"):
            card_title("🧪", t("dash.model_status"))
            ml = det.ml.summary()
            if ml["available"]:
                html(f'<div class="kv"><span>Mode</span><span class="badge ok">Hybrid</span></div><div class="kv"><span>Test accuracy</span><span>{ml["accuracy"]}%</span></div>'
                     f'<div class="kv"><span>F1</span><span>{ml["f1"]}%</span></div><div class="kv"><span>Dataset</span><span>{esc(ml["dataset"])}</span></div>')
            else:
                html('<div class="kv"><span>Mode</span><span class="badge warn">Heuristic</span></div><div class="kv"><span>Trained model</span><span>Not loaded</span></div>'
                     '<div class="kv"><span>Accuracy</span><span>Not measured</span></div>')
            card_title("🗄️", t("dash.db_status"))
            ds = stg.status
            cls = "ok" if ds.ok and not ds.fallback else "warn" if ds.ok else "bad"
            html(f'<div class="kv"><span>Backend</span><span class="badge {cls}">{esc(ds.label)}</span></div>' + (f'<div class="notice warn" style="margin-top:8px">{esc(ds.mysql_error or "")}</div>' if ds.fallback else ""))
    with st.container(key="card_d_quick"):
        card_title("⚡", t("dash.quick_actions"))
        q = st.columns(5)
        for col, (page, label, icon) in zip(q, (("detect", "nav.detector", "🎯"), ("url", "nav.url", "🔗"), ("image", "nav.image", "🖼️"), ("factcheck", "nav.factcheck", "✅"), ("vera", "nav.vera", "🤖"))):
            col.button(f"{icon} {t(label)}", key=f"qa_{page}", on_click=goto, args=(page,), use_container_width=True)
