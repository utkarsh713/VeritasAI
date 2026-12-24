"""HTML builders for detection results (verdict badge, metrics, red flags, explanation)."""
from __future__ import annotations

from typing import Dict, Optional

from utils.helpers import esc, fmt_pct
from utils.ui import t

HEURISTIC_LABEL = "HEURISTIC RISK SCORE – NOT A TRAINED MODEL"     # mandated wording (kept in English in every language)
HYBRID_LABEL = "TRAINED MODEL + HEURISTICS"


def _cls(verdict: Optional[str]) -> str:
    return {"FAKE": "fake", "SUSPICIOUS": "suspicious", "REAL": "real"}.get(verdict or "", "pending")


def _vlabel(v: str) -> str:
    return t(f"verdict.{v}") if v in ("FAKE", "SUSPICIOUS", "REAL") else v


def reliability_strip(r: Dict) -> str:
    rel = r.get("reliability")
    if rel == "unsupported":
        return f'<div class="warn-strip">🌐 <strong>{esc(t("res.unsupported"))}.</strong> {esc(r.get("language_warning") or "")}</div>'
    if rel == "low":
        return f'<div class="warn-strip">⚠ {esc(t("res.low_reliability"))}</div>'
    return ""


def verdict_badge(r: Optional[Dict]) -> str:
    if not r:
        return (f"""<div class="verdict-badge pending"><span class="verdict-label">{esc(t("det.awaiting"))}</span>
        <div style="font-size:12px;color:var(--muted);margin-top:4px">{esc(t("det.intro"))}</div>
        <div class="confidence-bar-wrap"><div style="display:flex;justify-content:space-between;font-size:12px;color:var(--muted)">
        <span>{esc(t("res.confidence"))}</span><span>–%</span></div><div class="confidence-bar-track"><div class="confidence-bar-fill" style="width:0%"></div></div></div></div>""")
    c = _cls(r["verdict"])
    hybrid = r.get("score_type") == "hybrid"
    chip = (f'<span class="score-chip model">{HYBRID_LABEL}</span>' if hybrid else f'<span class="score-chip">{HEURISTIC_LABEL}</span>')
    caption = esc(t("res.hybrid_caption" if hybrid else "res.heuristic_caption"))
    return (f"""<div class="verdict-badge {c}"><span class="verdict-label">{esc(_vlabel(r["verdict"]))}</span>
    <div style="font-size:12px;color:var(--muted);margin-top:4px">{esc(r.get("verdict_label", ""))}</div>
    <div class="confidence-bar-wrap {c}"><div style="display:flex;justify-content:space-between;font-size:12px;color:var(--muted)">
    <span>{esc(t("res.confidence"))}</span><span>{r["confidence"]}%</span></div>
    <div class="confidence-bar-track {c}"><div class="confidence-bar-fill" style="width:{r["confidence"]}%"></div></div></div>{chip}
    <div style="font-size:11px;color:var(--muted);margin-top:8px;line-height:1.4">{caption}</div>{reliability_strip(r)}</div>""")


def _row(key: str, val: str, color: str = "") -> str:
    return f'<div class="metric-row"><span class="metric-key">{esc(key)}</span><span class="metric-val {color}">{esc(val)}</span></div>'


def metrics_card(r: Dict) -> str:
    hybrid = r.get("score_type") == "hybrid"
    rows = [
        _row(t("res.sentiment"), r.get("sentiment") or "–", "blue"),
        _row(t("res.sensationalism"), f'{r.get("sensationalism_score", 0)}/100', "yellow"),
        _row(t("res.words"), str(r.get("word_count", "–"))),
        _row(t("res.readability"), f'{r.get("readability", "–")}' + (f' ({r["flesch_score"]})' if r.get("flesch_score") is not None else ""), "green"),
        _row(t("res.topic"), r.get("topic") or "–", "blue"),
    ]
    if hybrid:
        rows += [_row("AI Probability FAKE", fmt_pct(r["fake_probability"]), "red"), _row("AI Probability REAL", fmt_pct(r["real_probability"]), "green"),
                 _row("Model-only P(FAKE)", fmt_pct(r.get("ml_probability_fake")), "blue")]
    else:
        rows += [_row("Heuristic FAKE score", fmt_pct(r["fake_probability"]), "red"), _row("Heuristic REAL score", fmt_pct(r["real_probability"]), "green")]
    return f'<div class="card"><div class="card-body" style="padding:16px;display:flex;flex-direction:column;gap:8px">{"".join(rows)}</div></div>'


def flags_card(r: Dict) -> str:
    flags = r.get("red_flags") or []
    if not flags:
        return ""
    items = "".join(f'<div class="red-flag-item">{esc(f)}</div>' for f in flags)
    return (f'<div class="card"><div class="card-body" style="padding:16px"><div style="font-size:12px;font-weight:700;color:var(--red);'
            f'letter-spacing:1px;margin-bottom:10px;font-family:var(--font-display)">⚠ {esc(t("res.flags").upper())}</div><div class="red-flags-list">{items}</div></div></div>')


def explanation_card(r: Dict, footer: str = "") -> str:
    items = "".join(f'<div class="explanation-item">{esc(e)}</div>' for e in r.get("explanation", []))
    recs = "".join(f'<div class="explanation-item" style="border-left-color:var(--yellow)">{esc(x["icon"])} {esc(x["text"])}</div>' for x in r.get("recommendations", []))
    return (f'<div class="card"><div class="card-body" style="padding:16px"><div style="font-size:12px;font-weight:700;color:var(--blue);'
            f'letter-spacing:1px;margin-bottom:10px;font-family:var(--font-display)">🤖 {esc(t("res.explanation").upper())}</div>'
            f'<div class="explanation-list">{items}</div>'
            f'<div style="font-size:12px;font-weight:700;color:var(--yellow);letter-spacing:1px;margin:14px 0 10px;font-family:var(--font-display)">{esc(t("res.next_steps").upper())}</div>'
            f'<div class="explanation-list">{recs}</div>{footer}</div></div>')


def result_panel(r: Optional[Dict], footer: str = "") -> str:
    if not r:
        return f'<div class="result-panel">{verdict_badge(None)}</div>'
    return f'<div class="result-panel">{verdict_badge(r)}{metrics_card(r)}{flags_card(r)}{explanation_card(r, footer)}</div>'


def verdict_pill(v: str) -> str:
    return f'<span class="label-pill {_cls(v)}">{esc(_vlabel(v))}</span>'


def row_to_result(d: Dict) -> Dict:
    """Convert a stored detection row (``Storage.get_detection``) back into the shape the card builders expect."""
    det = d.get("details") or {}
    return {**d, "label": d["verdict"], "verdict_label": det.get("verdict_label", ""), "recommendations": det.get("recommendations", []),
            "reliability": det.get("reliability"), "language_warning": det.get("language_warning") or "", "sensationalism_score": d.get("sensationalism"),
            "flesch_score": det.get("flesch_score"), "ml_probability_fake": det.get("ml_probability_fake"), "score_type": d.get("score_type")}
