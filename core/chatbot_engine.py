
"""VERA – Verified Real-time Analysis Assistant.

Gemini is the primary online provider, with Anthropic as an alternative.
If online providers are unavailable, VERA uses deterministic local replies.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

import requests

from config.settings import get_settings

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are VERA (Verified Real-time Analysis Assistant), the assistant inside VeritasAI, a fake-news risk analysis platform.

Rules:
- Be precise, calm and non-partisan; never take political sides.
- VeritasAI's detector estimates risk from language patterns. It cannot verify facts.
- A REAL verdict is not proof an article is true, and FAKE is not proof it is false.
- Never claim a particular accuracy unless measured metrics are provided.
- Recommend cross-checking with reputable outlets and fact-checkers such as Alt News, BOOM, PIB Fact Check, Reuters, BBC and The Hindu.
- Do not claim to browse the internet or check live news.
- Keep answers concise, using simple markdown.
- Help with detection results, misinformation patterns, media literacy, NLP/ML concepts and VeritasAI.
"""

INTENTS = [
    ("greeting", r"\b(hello|hi|hey|hola|namaste|greetings|good (morning|afternoon|evening))\b"),
    ("who", r"\b(who are you|what are you|your name|vera)\b"),
    ("explain_result", r"\b(why|explain|reason|result|verdict|score|confidence|flag|flags|classified|label(led)?)\b"),
    ("how_it_works", r"\b(how (does|do|is|are)|algorithm|nlp|tf-?idf|model|machine learning|work|works|detect(s|ion)?|accura(cy|te)|train(ed|ing)?)\b"),
    ("trusted_sources", r"\b(source|sources|trust(ed|worthy)?|reliable|credible|where (can|should) i (read|get)|outlets?|fact-?check(er|ers)?)\b"),
    ("tips", r"\b(tips?|advice|spot|identify|recogni[sz]e|check|verify|verification|stay safe|protect)\b"),
    ("fake_news", r"\b(fake|misinformation|disinformation|hoax|propaganda|false|rumou?rs?|clickbait|conspiracy|deepfake)\b"),
    ("media_literacy", r"\b(media literacy|bias(ed)?|critical thinking|echo chamber|source evaluation)\b"),
    ("news", r"\b(news|article|headline|headlines|story|report)\b"),
    ("thanks", r"\b(thanks|thank you|thx|great|awesome)\b"),
]

REPLIES = {
    "greeting": "Hello! I'm **VERA** — Verified Real-time Analysis Assistant. I can explain detection results, describe common misinformation patterns, and suggest ways to verify what you read. What would you like to know? 🤖",
    "who": "I'm **VERA**, the assistant inside VeritasAI. I help you interpret detector results and build media-literacy skills. I cannot browse the web or verify facts myself.",
    "how_it_works": "VeritasAI scores an article's **risk** from language patterns:\n\n• **NLP indicators** — sensational wording, emotional language, ALL-CAPS and absolute claims\n• **Credibility signals** — attribution, named institutions and outlets\n• **Optional trained model** — TF-IDF + Logistic Regression\n\nThe result is a risk indicator, not proof of truth or falsehood.",
    "trusted_sources": "Reliable places to cross-check a story:\n\n**India:** PIB Fact Check, The Hindu, Indian Express, NDTV\n**International:** Reuters, AP News, BBC, The Guardian\n**Fact-checkers:** Alt News, BOOM, Snopes, PolitiFact, AFP Fact Check\n\nCompare at least 2–3 independent sources.",
    "tips": "Quick checklist:\n\n1. **Source** — check the website or account.\n2. **Date** — check whether an old story is recycled.\n3. **Author** — verify the byline.\n4. **Evidence** — look for primary sources.\n5. **Images** — try reverse image search.\n6. **Emotion** — slow down when a post creates outrage or fear.",
    "fake_news": "**Misinformation** is false or misleading content spread with or without intent to deceive.\n\nWarning signs include shocking headlines, anonymous sources, emotional manipulation, unsupported claims and urgent requests to share.",
    "media_literacy": "**Media literacy** means asking: Who made this? What evidence is given? What is missing? Lateral reading helps evaluate unfamiliar sources.",
    "news": "To analyze an article, paste it into the **Detector**, or use the **URL Analyzer**. You can also analyze a card in **Live News**.",
    "thanks": "You're welcome! Stay curious and keep verifying. 🔍",
    "default": "I'm VERA, focused on news verification and misinformation. I can explain detector results, describe fake-news patterns, suggest trusted sources, or share media-literacy tips. What would you like to know?",
}

_CTX_RX = re.compile(
    r"\b(this|that|it|my|the|last|latest|previous)\b.*\b(article|text|result|verdict|news|score|post|flag|flags|analysis|detection)\b|"
    r"\b(why|explain|reason)\b.*\b(flagged|fake|real|suspicious|verdict|score|rated|marked)\b|"
    r"\b(red flags?|verdict|my result)\b",
    re.I,
)


def context_is_relevant(message: str) -> bool:
    """Only attach the latest detection when the question is about it."""
    return bool(_CTX_RX.search(message or ""))


@dataclass
class ChatReply:
    text: str
    mode: str
    note: str = ""



class ChatbotEngine:
    def __init__(self):
        self.s = get_settings()

    @property
    def online_available(self) -> bool:
        return self.s.has_gemini or self.s.has_anthropic

    @property
    def provider(self) -> str:
        if self.s.has_gemini:
            return "Gemini"
        if self.s.has_anthropic:
            return "Anthropic"
        return "Offline"

    # ------------------------------------------------------------------
    def respond(
        self,
        message: str,
        history: Optional[List[Dict]] = None,
        context: Optional[Dict] = None,
    ) -> ChatReply:

        message = (message or "").strip()

        if not message:
            return ChatReply("Please type a question.", "fallback")

        if context and not context_is_relevant(message):
            context = None

        history = history or []
        errors = []

        # Gemini is the primary provider.
        if self.s.has_gemini:
            try:
                answer = self._call_gemini(message, history, context)
                return ChatReply(answer, "online")
            except Exception as exc:
                log.warning("Gemini call failed: %s", exc)
                errors.append(f"Gemini unavailable ({type(exc).__name__})")

        # Anthropic remains available as an alternative.
        if self.s.has_anthropic:
            try:
                answer = self._call_anthropic(message, history, context)
                return ChatReply(answer, "online")
            except Exception as exc:
                log.warning("Anthropic call failed: %s", exc)
                errors.append(f"Anthropic unavailable ({type(exc).__name__})")

        if errors:
            note = "; ".join(errors) + " — answering in Offline mode."
        else:
            note = "Offline mode (no GEMINI_API_KEY or ANTHROPIC_API_KEY configured)."

        return ChatReply(self._fallback(message, context), "fallback", note)

    # ------------------------------------------------------------------
    def _build_system(self, context: Optional[Dict]) -> str:
        system = SYSTEM_PROMPT

        if context and context.get("verdict"):
            system += (
                "\n\nMost recent detection result in this session:\n"
                f"- verdict: {context.get('verdict')} "
                f"(risk {context.get('risk_level')})\n"
                f"- fake score: {context.get('fake_probability')}% "
                f"via {context.get('score_type')} scoring\n"
                f"- sentiment: {context.get('sentiment')}, "
                f"sensationalism: {context.get('sensationalism_score')}/100\n"
                f"- red flags: "
                f"{'; '.join(context.get('red_flags', [])[:6]) or 'none'}\n"
                f"- reasons: "
                f"{'; '.join(context.get('explanation', [])[:5])}"
            )

        return system

    # ------------------------------------------------------------------
    def _prepare_history(
        self,
        message: str,
        history: List[Dict],
    ) -> List[Dict]:

        msgs = [
            {"role": h["role"], "content": h["content"]}
            for h in history[-8:]
            if h.get("role") in ("user", "assistant")
            and h.get("content")
        ]

        while msgs and msgs[0]["role"] != "user":
            msgs.pop(0)

        if (
            not msgs
            or msgs[-1]["role"] != "user"
            or msgs[-1]["content"] != message
        ):
            msgs.append({"role": "user", "content": message})

        return msgs

    # ------------------------------------------------------------------
    def _call_api(
        self,
        message: str,
        history: List[Dict],
        context: Optional[Dict],
    ) -> str:
        """Backward-compatible provider entry point."""

        if self.s.has_gemini:
            return self._call_gemini(message, history, context)

        if self.s.has_anthropic:
            return self._call_anthropic(message, history, context)

        raise RuntimeError("No online AI provider configured.")

    # ------------------------------------------------------------------
    def _call_gemini(
        self,
        message: str,
        history: List[Dict],
        context: Optional[Dict],
    ) -> str:

        system = self._build_system(context)
        msgs = self._prepare_history(message, history)

        contents = []

        for item in msgs:
            role = "model" if item["role"] == "assistant" else "user"

            contents.append({
                "role": role,
                "parts": [{"text": item["content"]}],
            })

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.s.gemini_model}:generateContent"
        )

        response = requests.post(
            url,
            headers={
                "x-goog-api-key": self.s.gemini_api_key,
                "content-type": "application/json",
            },
            json={
                "systemInstruction": {
                    "parts": [{"text": system}]
                },
                "contents": contents,
                "generationConfig": {
                    "maxOutputTokens": 700,
                    "temperature": 0.4,
                },
            },
            timeout=30,
        )

        try:
            data = response.json()
        except ValueError:
            data = {}

        if response.status_code != 200:
            error = data.get("error", {}).get(
                "message",
                f"HTTP {response.status_code}",
            )
            raise RuntimeError(f"Gemini API error: {error}")

        candidates = data.get("candidates", [])

        if not candidates:
            raise RuntimeError("Gemini returned no candidates.")

        parts = (
            candidates[0]
            .get("content", {})
            .get("parts", [])
        )

        answer = "".join(
            part.get("text", "")
            for part in parts
            if part.get("text")
        ).strip()

        if not answer:
            raise RuntimeError("Gemini returned an empty response.")

        return answer

    # ------------------------------------------------------------------
    def _call_anthropic(
        self,
        message: str,
        history: List[Dict],
        context: Optional[Dict],
    ) -> str:

        system = self._build_system(context)
        msgs = self._prepare_history(message, history)

        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.s.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": self.s.anthropic_model,
                "max_tokens": 700,
                "system": system,
                "messages": msgs,
            },
            timeout=25,
        )

        try:
            data = response.json()
        except ValueError:
            data = {}

        if response.status_code != 200:
            error = data.get("error", {}).get(
                "message",
                f"HTTP {response.status_code}",
            )
            raise RuntimeError(f"Anthropic API error: {error}")

        answer = "".join(
            block.get("text", "")
            for block in data.get("content", [])
            if block.get("type") == "text"
        ).strip()

        if not answer:
            raise RuntimeError("Anthropic returned an empty response.")

        return answer

    # ------------------------------------------------------------------
    def _fallback(self, message: str, context: Optional[Dict]) -> str:
        low = message.lower()
        matched = [
            name for name, rx in INTENTS
            if re.search(rx, low)
        ]

        has_ctx = bool(context and context.get("verdict"))

        about_result = has_ctx and (
            re.search(
                r"\b(this|that|it|my|the) "
                r"(article|text|result|verdict|news|score|post)\b",
                low,
            )
            or "explain" in matched
            or re.search(r"\bwhy\b", low)
            or re.search(r"\bresult|verdict|flag", low)
        )

        if about_result and (
            "explain_result" in matched
            or re.search(r"\b(this|my)\b", low)
        ):
            return self._explain_result(context)

        for name in (
            "greeting",
            "who",
            "how_it_works",
            "trusted_sources",
            "tips",
            "fake_news",
            "media_literacy",
            "news",
            "thanks",
        ):
            if name in matched:
                return REPLIES[name]

        if has_ctx and "explain_result" in matched:
            return self._explain_result(context)

        return REPLIES["default"]

    # ------------------------------------------------------------------
    @staticmethod
    def _explain_result(c: Dict) -> str:
        verdict = c.get("verdict", "UNKNOWN")

        kind = (
            "heuristic risk score"
            if c.get("score_type") == "heuristic"
            else "blended model + heuristic score"
        )

        lines = [
            f"The last article was rated **{verdict}** "
            f"(fake-risk **{c.get('fake_probability')}%**, a {kind})."
        ]

        flags = c.get("red_flags") or []

        if flags:
            lines.append(
                "**Red flags found:**\n"
                + "\n".join(f"• {flag}" for flag in flags[:5])
            )

        reasons = [
            reason
            for reason in (c.get("explanation") or [])
            if not reason.startswith("ℹ️")
        ][:3]

        if reasons:
            lines.append(
                "**Why:**\n"
                + "\n".join(f"• {reason}" for reason in reasons)
            )

        lines.append(
            "Remember: this estimates *language risk*, not factual truth — "
            + (
                "a REAL verdict does **not** prove the article is accurate. "
                if verdict == "REAL"
                else "verify the claims independently. "
            )
            + "Cross-check with 2–3 trusted sources."
        )

        return "\n\n".join(lines)

