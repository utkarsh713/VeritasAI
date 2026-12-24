"""Personal analytics – every chart is computed from the logged-in user's own records."""
import streamlit as st

from components import charts
from utils.helpers import esc, fmt_int
from utils.ui import get_storage, html, t
from views._common import chart_card, empty


def render(user) -> None:
    stg, uid = get_storage(), user.id
    s = stg.summary(user_id=uid)
    total = s["total"]
    if total == 0:
        html(f'<div class="notice info">📊 {esc(t("an.empty"))}</div>')
    pct = lambda n: f"{(100 * n / total):.1f}%" if total else "–"      # noqa: E731
    html(f"""<div class="stats-grid">
      <div class="stat-card"><div class="stat-icon">🔍</div><span class="stat-number">{fmt_int(total)}</span><div class="stat-label">{esc(t("dash.total"))}</div></div>
      <div class="stat-card green-top"><div class="stat-icon">✅</div><span class="stat-number green">{pct(s["real"])}</span><div class="stat-label">{esc(t("dash.real"))} ({fmt_int(s["real"])})</div></div>
      <div class="stat-card red-top"><div class="stat-icon">🚨</div><span class="stat-number red">{pct(s["fake"])}</span><div class="stat-label">{esc(t("dash.fake"))} ({fmt_int(s["fake"])})</div></div>
      <div class="stat-card yellow-top"><div class="stat-icon">⚠️</div><span class="stat-number yellow">{pct(s["suspicious"])}</span><div class="stat-label">{esc(t("dash.suspicious"))} ({fmt_int(s["suspicious"])})</div></div></div>""")
    tab_d, tab_w, tab_m = st.tabs([t("an.daily"), t("an.weekly"), t("an.monthly")])
    with tab_d:
        n = st.select_slider("Days", [7, 14, 30], value=14, key="an_days")
        chart_card("a_daily", "📈", t("an.daily"), charts.trend_line(stg.daily_counts(n, user_id=uid)), total > 0)
    with tab_w:
        chart_card("a_weekly", "📅", t("an.weekly"), charts.stacked_activity(stg.weekly_counts(8, user_id=uid)), total > 0)
    with tab_m:
        chart_card("a_monthly", "🗓️", t("an.monthly"), charts.stacked_activity(stg.monthly_counts(6, user_id=uid)), total > 0)
    c1, c2 = st.columns(2)
    with c1:
        chart_card("a_risk", "🛡️", t("dash.risk"), charts.risk_bar(stg.risk_counts(user_id=uid)), total > 0)
    with c2:
        sent = stg.sentiment_counts(user_id=uid)
        chart_card("a_sent", "💬", t("an.sentiment"), charts.simple_donut(sent, ["#18C98A", "#8089A8", "#FF5268"]), sum(sent.values()) > 0)
    c3, c4 = st.columns(2)
    with c3:
        th = stg.theme_counts(user_id=uid)
        chart_card("a_topics", "🔥", t("an.topics"), charts.topics_bar(th) if th else None, bool(th), "No recurring topics detected yet.")
    with c4:
        cv = stg.category_verdict_counts(user_id=uid)
        chart_card("a_cat", "🏷️", t("dash.categories"), charts.category_stacked(cv) if cv else None, bool(cv))
