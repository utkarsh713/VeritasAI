"""Bidirectional voice-input component (browser Web Speech API → Python)."""
from pathlib import Path
from typing import Optional

import streamlit.components.v1 as components

_dir = Path(__file__).parent / "voice_component"
_voice = components.declare_component("veritas_voice", path=str(_dir))


def voice_input(lang: str = "en-IN", key: str = "voice") -> Optional[dict]:
    """Returns ``{"text": str, "id": str}`` after the user dictates, else ``None``."""
    return _voice(lang=lang, key=key, default=None)
