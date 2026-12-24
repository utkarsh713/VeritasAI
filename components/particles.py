"""Animated background particles (the original created 40 <div>s with JS; here the
same markup is pre-generated – the animation itself is pure CSS)."""
import random
from functools import lru_cache

import streamlit as st

COLORS = ["#ff1a1a", "#00d4ff", "#ffd700", "#00ff88", "#ff6600"]


@lru_cache(maxsize=1)
def _markup() -> str:
    rnd = random.Random(7)
    parts = []
    for _ in range(40):
        size = rnd.random() * 4 + 1
        parts.append(
            f'<div class="particle" style="width:{size:.1f}px;height:{size:.1f}px;left:{rnd.random()*100:.1f}%;'
            f'background:{rnd.choice(COLORS)};animation-duration:{rnd.random()*20+15:.1f}s;'
            f'animation-delay:{rnd.random()*20:.1f}s"></div>')
    return '<span class="vx-fixed"></span><div id="particles">' + "".join(parts) + "</div>"


def render_particles() -> None:
    st.markdown(_markup(), unsafe_allow_html=True)
