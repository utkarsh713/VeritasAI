"""Plotly charts in the VeritasAI SaaS palette (dark/light aware).  All data comes from the user's own DB records."""
from __future__ import annotations

from typing import Dict, List

import plotly.graph_objects as go
import streamlit as st

PAL = {"red": "#FF5268", "blue": "#168BFF", "cyan": "#25D9FF", "yellow": "#FFB547", "green": "#18C98A", "purple": "#713CFF"}
RGBA = {"FAKE": "rgba(255,82,104,0.85)", "SUSPICIOUS": "rgba(255,181,71,0.85)", "REAL": "rgba(24,201,138,0.85)"}
CAT_COLORS = ["#713CFF", "#168BFF", "#25D9FF", "#18C98A", "#FFB547", "#FF5268", "#8089A8", "#B58CFF"]


def _light() -> bool:
    try:
        return st.session_state.get("theme") == "light"
    except Exception:
        return False


def _base(fig: go.Figure, height: int = 240) -> go.Figure:
    muted = "#3E4663" if _light() else "#8089A8"
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Inter, sans-serif", color=muted, size=12), hoverlabel=dict(bgcolor="#151B35", font=dict(family="Inter", color="#E8ECFA")))
    grid = "rgba(24,32,80,0.08)" if _light() else "rgba(255,255,255,0.06)"
    fig.update_xaxes(gridcolor=grid, zeroline=False)
    fig.update_yaxes(gridcolor=grid, zeroline=False)
    return fig


def _int_ticks(fig: go.Figure, maxval: int, axis: str = "y") -> None:
    """Counts are whole numbers – avoid 0.2 / 0.4 tick labels on small data."""
    upd = fig.update_yaxes if axis == "y" else fig.update_xaxes
    upd(tickformat="d", rangemode="tozero", **({"dtick": 1} if maxval < 6 else {}))


def distribution_donut(real: int, fake: int, suspicious: int, labels=("Real", "Suspicious", "Fake")) -> go.Figure:
    fig = go.Figure(go.Pie(labels=list(labels), values=[real, suspicious, fake], hole=0.66, sort=False, textinfo="percent", textposition="inside",
                           insidetextorientation="horizontal", marker=dict(colors=[RGBA["REAL"], RGBA["SUSPICIOUS"], RGBA["FAKE"]], line=dict(color="rgba(0,0,0,0)", width=0))))
    fig.update_layout(legend=dict(orientation="h", y=-0.05, x=0.5, xanchor="center"))
    return _base(fig)


def simple_donut(values: Dict[str, int], colors: List[str]) -> go.Figure:
    fig = go.Figure(go.Pie(labels=list(values), values=list(values.values()), hole=0.62, sort=False, marker=dict(colors=colors), textinfo="percent"))
    fig.update_layout(legend=dict(orientation="h", y=-0.05, x=0.5, xanchor="center"))
    return _base(fig)


def trend_line(days: List[Dict]) -> go.Figure:
    x = [f'{d["label"]} {d["date"][8:]}' for d in days]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[d["total"] for d in days], name="All", mode="lines+markers", line=dict(color=PAL["blue"], width=3, shape="spline"),
                             fill="tozeroy", fillcolor="rgba(22,139,255,0.12)", marker=dict(size=6)))
    fig.add_trace(go.Scatter(x=x, y=[d["fake"] for d in days], name="Fake", mode="lines+markers", line=dict(color=PAL["red"], width=2, shape="spline"), marker=dict(size=5)))
    fig.update_xaxes(tickangle=0)
    fig.update_layout(legend=dict(orientation="h", y=-0.22, x=0.5, xanchor="center"))
    out = _base(fig, 260)
    _int_ticks(out, max([d["total"] for d in days] + [0]))
    return out


def stacked_activity(series: List[Dict]) -> go.Figure:
    x = [d["label"] for d in series]
    fig = go.Figure()
    for key, name, col in (("real", "Real", RGBA["REAL"]), ("suspicious", "Suspicious", RGBA["SUSPICIOUS"]), ("fake", "Fake", RGBA["FAKE"])):
        fig.add_trace(go.Bar(x=x, y=[d[key] for d in series], name=name, marker=dict(color=col, cornerradius=4)))
    fig.update_layout(barmode="stack", legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"))
    out = _base(fig, 260)
    _int_ticks(out, max([d["total"] for d in series] + [0]))
    return out


def category_bar(cats: Dict[str, int]) -> go.Figure:
    names, vals = list(cats), list(cats.values())
    fig = go.Figure(go.Bar(x=names, y=vals, marker=dict(color=CAT_COLORS[: len(names)] * 2, cornerradius=6)))
    out = _base(fig)
    _int_ticks(out, max(vals + [0]))
    return out


def category_stacked(data: Dict[str, Dict[str, int]]) -> go.Figure:
    cats = sorted(data, key=lambda c: -sum(data[c].values()))
    fig = go.Figure()
    for v, name in (("REAL", "Real"), ("SUSPICIOUS", "Suspicious"), ("FAKE", "Fake")):
        fig.add_trace(go.Bar(x=cats, y=[data[c].get(v, 0) for c in cats], name=name, marker=dict(color=RGBA[v])))
    fig.update_layout(barmode="stack", legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"))
    return _base(fig, 260)


def risk_bar(risk: Dict[str, int]) -> go.Figure:
    names = ["LOW", "MEDIUM", "HIGH"]
    fig = go.Figure(go.Bar(x=[risk.get(n, 0) for n in names], y=names, orientation="h",
                           marker=dict(color=[RGBA["REAL"], RGBA["SUSPICIOUS"], RGBA["FAKE"]], cornerradius=6)))
    out = _base(fig, 200)
    _int_ticks(out, max(risk.values() or [0]), "x")
    out.update_yaxes(autorange="reversed", showgrid=False)
    return out


def topics_bar(items: List[Dict]) -> go.Figure:
    items = items[::-1]
    fig = go.Figure(go.Bar(x=[i["count"] for i in items], y=[i["topic"] for i in items], orientation="h", marker=dict(color=PAL["purple"], cornerradius=6)))
    out = _base(fig, max(200, 38 * len(items) + 40))
    _int_ticks(out, max([i["count"] for i in items] + [0]), "x")
    out.update_yaxes(showgrid=False)
    return out
