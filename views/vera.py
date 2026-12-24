"""VERA AI Assistant – full-page chat sharing history with the floating widget."""
import streamlit as st

from components.chatbot import answer_pending, clear_chat, mode_label
from core.chatbot_engine import context_is_relevant
from utils.helpers import esc
from utils.ui import get_chatbot, html, t


def render(user) -> None:
    s = st.session_state
    chatbot = get_chatbot()
    online = chatbot.online_available
    provider = chatbot.provider
    c1, c2 = st.columns([4, 1], vertical_alignment="center")
    c1.markdown(f'<div class="vx"><span class="badge {"ok" if online else "warn"}">{"● ONLINE • " + esc(provider.upper()) + " AI" if online else "● OFFLINE MODE (rule-based)"}</span> '
                f'<span style="font-size:12px;color:var(--muted);margin-left:8px">{esc(mode_label())}</span></div>', unsafe_allow_html=True)
    c2.button("🧹 Clear conversation", key="vera_clear", on_click=clear_chat, use_container_width=True)
    if not online:
        html('<div class="notice info">ℹ️ VERA is running in <strong>offline mode</strong> (no Gemini or Anthropic API key configured, or the AI service is unreachable). '
             'Answers come from built-in rules. VERA never verifies facts — it explains results and how to verify.</div>')
    if s.get("last_result"):
        r = s.last_result
        st.caption(f"Your latest result ({r['verdict']}, {r['fake_probability']}%) is used as context only when your question is about it.")
    for m in s.chat_messages:
        with st.chat_message("user" if m["role"] == "user" else "assistant", avatar=None if m["role"] == "user" else "🤖"):
            st.markdown(m["content"])
            if m.get("note"):
                st.caption(m["note"])
    prompt = st.chat_input("Ask VERA about fake news, your results, or how to verify a claim…", max_chars=1000, key="vera_input")
    if prompt:
        s.chat_messages.append({"role": "user", "content": prompt.strip()[:1000]})
        with st.spinner("VERA is thinking…"):
            answer_pending()
        st.rerun()


