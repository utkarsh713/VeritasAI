"""PDF detection report (ReportLab).  Built fully in memory; returns ``bytes``."""
from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Dict, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DISCLAIMER = ("This report provides an automated language-based risk assessment. It does not establish the factual truth of an article. "
              "Independent verification from reliable sources is recommended.")
VERDICT_COLORS = {"FAKE": "#FF5268", "SUSPICIOUS": "#FFB547", "REAL": "#18C98A"}
_MAP = {"\u2014": "-", "\u2013": "-", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2026": "...", "\u2022": "-", "\u00a0": " "}


def pdf_safe(text: str) -> tuple[str, bool]:
    """Helvetica supports Latin-1 only: map common punctuation, drop emoji / other scripts.  Returns (text, lost_chars)."""
    lost = False
    out = []
    for ch in str(text or ""):
        ch = _MAP.get(ch, ch)
        if len(ch) > 1:                                   # multi-character replacement such as "..." for an ellipsis
            out.append(ch)
            continue
        if ord(ch) < 256 and (ch >= " " or ch in "\n\t"):
            out.append(ch)
        elif ch in ("\ufe0f", "\u200d"):
            continue
        else:
            if ch.isalpha():
                lost = True
    return re.sub(r"[ \t]{2,}", " ", "".join(out)).strip(), lost


def build_report(d: Dict, *, user_name: str = "", excerpt_chars: int = 1200) -> bytes:
    """``d`` is a full detection row as returned by ``Storage.get_detection``."""
    details = d.get("details") or {}
    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1b2238"))
    h2 = ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#713CFF"), spaceBefore=10, spaceAfter=4)
    small = ParagraphStyle("s", parent=base, fontSize=8, leading=11, textColor=colors.HexColor("#5b6478"))
    bullet = ParagraphStyle("bl", parent=base, leftIndent=12, bulletIndent=2)
    lost_any = False

    def P(text: str, style=base, raw: bool = False):
        nonlocal lost_any
        t, lost = pdf_safe(text)
        lost_any = lost_any or lost
        return Paragraph(t if raw else escape(t), style)

    verdict = d.get("verdict", "?")
    vcol = colors.HexColor(VERDICT_COLORS.get(verdict, "#713CFF"))
    hybrid = d.get("score_type") == "hybrid"
    mode = "Hybrid (trained model + heuristics)" if hybrid else "Heuristic risk score - NOT a trained model"
    created = d.get("created_at")
    when = created.strftime("%d %b %Y, %H:%M UTC") if isinstance(created, datetime) else str(created or "")
    src = {"text": "Pasted text", "voice": "Voice input", "url": "URL article", "news": "Live news item", "image": "Image (OCR)"}.get(d.get("source"), d.get("source") or "-")

    story = [P("VeritasAI", ParagraphStyle("t", parent=base, fontName="Helvetica-Bold", fontSize=22, textColor=colors.HexColor("#168BFF"))),
             P("Detection Report", ParagraphStyle("t2", parent=base, fontSize=13, textColor=colors.HexColor("#5b6478"))),
             HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#713CFF"), spaceBefore=4, spaceAfter=8)]
    meta = [["Report ID", f"#{d.get('public_id', '-')}"], ["Analysis date", when], ["Input source", src]]
    if user_name:
        meta.append(["Prepared for", user_name])
    if d.get("source_url"):
        meta.append(["Source URL", d["source_url"]])
    if d.get("title"):
        meta.append(["Article title", d["title"]])
    meta.append(["Analysis mode", mode])
    meta_tbl = Table([[P(k, small), P(str(v))] for k, v in meta], colWidths=[35 * mm, 135 * mm])
    meta_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 2)]))
    story += [meta_tbl, Spacer(1, 8)]

    banner = Table([[P(f"<b>{escape(verdict)}</b>", ParagraphStyle("v", parent=base, fontSize=20, textColor=colors.white, alignment=TA_CENTER), raw=True),
                     P(f"Risk score: {d.get('fake_probability', '-')}%<br/>Confidence: {d.get('confidence', '-')}%<br/>Risk level: {d.get('risk_level', '-')}",
                       ParagraphStyle("v2", parent=base, textColor=colors.white), raw=True)]], colWidths=[55 * mm, 115 * mm])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), vcol), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10), ("ROUNDEDCORNERS", [6, 6, 6, 6])]))
    story += [banner, Spacer(1, 6)]
    if details.get("language_warning") or details.get("reliability") == "unsupported":
        story.append(P("Warning: this text is not in English - the analysis engine is built for English news, so this result is NOT reliable.", ParagraphStyle("w", parent=base, textColor=colors.HexColor("#b36b00"), fontName="Helvetica-Bold")))
    elif details.get("reliability") == "low":
        story.append(P("Warning: very short text (under 30 words) - low reliability.", ParagraphStyle("w", parent=base, textColor=colors.HexColor("#b36b00"), fontName="Helvetica-Bold")))

    story.append(P("Linguistic metrics", h2))
    rows = [["Sentiment", d.get("sentiment") or "-"], ["Sensationalism", f"{d.get('sensationalism', 0)}/100"], ["Word count", str(d.get("word_count", "-"))],
            ["Readability", f"{d.get('readability') or '-'}" + (f" (Flesch {details['flesch_score']})" if details.get("flesch_score") is not None else "")],
            ["Topic (keyword based)", d.get("topic") or "-"], ["Heuristic score", f"{details.get('heuristic_score', '-')}%"]]
    if details.get("ml_probability_fake") is not None:
        rows.append(["Trained-model P(fake)", f"{details['ml_probability_fake']}%"])
    t = Table([[P(k, small), P(v)] for k, v in rows], colWidths=[50 * mm, 120 * mm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d9dcec")), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story.append(t)

    story.append(P("Red flags", h2))
    flags = d.get("red_flags") or []
    story += [Paragraph(f"&bull; {escape(pdf_safe(f)[0])}", bullet) for f in flags] if flags else [P("No red flags were triggered.")]
    story.append(P("Explanation", h2))
    story += [Paragraph(f"&bull; {escape(pdf_safe(e)[0])}", bullet) for e in (d.get("explanation") or [])]
    recs = details.get("recommendations") or []
    if recs:
        story.append(P("Recommended next steps", h2))
        story += [Paragraph(f"&bull; {escape(pdf_safe(r.get('text', ''))[0])}", bullet) for r in recs]

    story.append(P("Analysed text (excerpt)", h2))
    text = d.get("article_text") or d.get("preview") or ""
    ex = " ".join(text.split())
    story.append(P(ex[:excerpt_chars] + ("..." if len(ex) > excerpt_chars else ""), ParagraphStyle("ex", parent=base, backColor=colors.HexColor("#f3f4fb"), borderPadding=6, leading=13)))
    if lost_any:
        story.append(P("Note: characters outside the Latin alphabet (e.g. Hindi script, emoji) cannot be shown in this PDF and were omitted.", small))
    story += [Spacer(1, 10), HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#c8cce0")), Spacer(1, 4),
              P(f"<b>Disclaimer.</b> {DISCLAIMER}", ParagraphStyle("dis", parent=small, fontSize=8.5), raw=True),
              P(f"Model version: {d.get('model_version', '-')}  |  Generated by VeritasAI", small)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#713CFF"))
        canvas.rect(0, A4[1] - 6, A4[0], 6, stroke=0, fill=1)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#5b6478"))
        canvas.drawString(20 * mm, 10 * mm, f"VeritasAI report #{d.get('public_id', '-')}")
        canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title=f"VeritasAI Report {d.get('public_id', '')}", author="VeritasAI", pageCompression=0).build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
