"""Small helpers shared by several views."""
import streamlit as st

from components.charts import _base  # noqa: F401  (re-export for tests)
from utils.helpers import esc
from utils.ui import html, t


def card_title(icon: str, text: str) -> None:
    html(f'<div class="card-title"><span>{icon}</span>{esc(text)}</div>')


def empty(icon: str, msg: str) -> None:
    html(f'<div class="empty-state"><span class="big">{icon}</span>{esc(msg)}</div>')


def chart_card(key: str, icon: str, title: str, fig, has_data: bool, empty_msg: str | None = None) -> None:
    with st.container(key=f"card_{key}"):
        card_title(icon, title)
        if has_data:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"plot_{key}")
        else:
            empty("📊", empty_msg or t("an.empty"))
