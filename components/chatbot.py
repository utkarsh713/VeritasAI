"""VERA chatbot: floating widget (fragment) + shared helpers used by the full-page assistant.

History lives in ``st.session_state.chat_messages`` (per browser session, cleared on logout).
Two-phase reply: the user message is stored first (typing dots shown) and the answer is generated afterwards.
"""
import streamlit as st

from utils.helpers import format_bold
from utils.ui import GREETING, get_chatbot, html


def _toggle() -> None:
    st.session_state.chat_open = not st.session_state.chat_open


def clear_chat() -> None:
    st.session_state.chat_messages = [{"role": "assistant", "content": GREETING, "mode": "greeting"}]
    st.session_state.chat_pending = False


def _submit() -> None:
    msg = (st.session_state.get("chat_input") or "").strip()
    if msg:
        st.session_state.chat_messages.append({"role": "user", "content": msg[:1000]})
        st.session_state.chat_pending = True


def answer_pending() -> None:
    """Phase 2: generate VERA's reply for the last user message."""
    s = st.session_state
    msgs = s.chat_messages
    last_user = next((m["content"] for m in reversed(msgs) if m["role"] == "user"), "")
    history = [{"role": m["role"], "content": m["content"]} for m in msgs if m.get("mode") != "greeting"]
    reply = get_chatbot().respond(last_user, history, s.get("last_result"))
    msgs.append({"role": "assistant", "content": reply.text, "mode": reply.mode, "note": reply.note if reply.mode == "fallback" else ""})
    s.chat_pending = False


def mode_label() -> str:
    chatbot = get_chatbot()
    return f"Online • {chatbot.provider} AI" if chatbot.online_available else "Offline mode • rule-based answers"


def _bubbles(messages, pending: bool) -> str:
    out = []
    for m in messages:
        role = "user" if m["role"] == "user" else "bot"
        note = f'<div class="chat-note">{format_bold(m["note"])}</div>' if role == "bot" and m.get("note") else ""
        out.append(f'<div class="chat-msg {role}"><div class="chat-bubble">{format_bold(m["content"])}</div>{note}</div>')
    if pending:
        out.append('<div class="chat-msg bot"><div class="chat-bubble"><div class="typing-indicator"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div></div></div>')
    return "".join(out)


@st.fragment
def render_chat() -> None:
    s = st.session_state
    with st.container(key="chatwidget"):
        if s.chat_open:
            with st.container(key="chatwin"):
                html(f"""<div class="chat-window"><div class="chat-header"><div class="chat-avatar">🤖</div><div class="chat-header-info">
                <div class="chat-name">VERA — AI Assistant</div><div class="chat-status">{mode_label()}</div></div></div>
                <div class="chat-messages" id="chatMessages"><div class="inner">{_bubbles(s.chat_messages, s.chat_pending)}</div></div></div>""")
                with st.form("chat_form", clear_on_submit=True):
                    c1, c2 = st.columns([6, 1], vertical_alignment="center")
                    c1.text_input("Message", key="chat_input", placeholder="Ask VERA anything...", label_visibility="collapsed", max_chars=1000)
                    c2.form_submit_button("➤", on_click=_submit)
                st.button("Clear chat", key="chat_clear", on_click=clear_chat)
        st.button("🤖", key="chat_toggle", on_click=_toggle)
    if s.chat_pending:
        answer_pending()
        st.rerun(scope="fragment")

