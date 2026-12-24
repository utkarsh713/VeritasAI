"""Input validation shared by the detector and URL analyzer."""
from __future__ import annotations

from typing import Optional

from config.constants import MAX_CHARS, MIN_CHARS


def validate_text(text: Optional[str]) -> Optional[str]:
    """Return a user-facing error message, or ``None`` when the text is acceptable."""
    t = (text or "").strip()
    if not t:
        return "Please paste some news text first."
    if len(t) < MIN_CHARS:
        return f"Please enter at least {MIN_CHARS} characters of news text (you entered {len(t)})."
    if len(t) > MAX_CHARS:
        return f"Text is too long ({len(t):,} characters). The limit is {MAX_CHARS:,} characters."
    if not any(ch.isalpha() for ch in t):
        return "The text must contain words, not only numbers or symbols."
    return None
