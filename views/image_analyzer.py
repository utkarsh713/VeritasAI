"""Image news analyzer: upload → OCR → edit text → analyze.  Images are processed in memory only."""
import streamlit as st

from components.result_actions import render_actions
from components.result_cards import result_panel
from config.constants import MAX_CHARS
from utils.helpers import esc
from utils.image_ocr import MAX_BYTES, OCRError, available_engines, extract_text, validate_image
from utils.ui import html, t
from utils.validators import validate_text
from views._common import card_title
from views.analyzer import analyze_and_save


def _reset_for_new_file() -> None:
    s = st.session_state
    s.ocr_text, s.ocr_meta, s.img_result, s.img_error = "", None, None, None
    s.pop("w_ocr_text", None)


def render(user) -> None:
    s = st.session_state
    s.setdefault("img_result", None)
    s.setdefault("img_error", None)
    engines = available_engines()
    left, right = st.columns([1.4, 1], gap="medium")
    with left, st.container(key="card_img"):
        card_title("🖼️", t("nav.image"))
        html(f'<p style="font-size:13px;color:var(--muted)">Upload a PNG or JPG screenshot of a news article or social post (max {MAX_BYTES // 1048576} MB). '
             'The image is read in memory to extract text and is <strong>never stored</strong>.</p>')
        if not engines:
            html('<div class="notice warn">⚠ No OCR engine is installed on this server, so text cannot be extracted automatically. '
                 'Install <strong>Tesseract</strong> (see README) — or type/paste the text in the box below and analyze it.</div>')
        up = st.file_uploader("Upload image", type=["png", "jpg", "jpeg"], key="img_upload", label_visibility="collapsed")
        if up is not None:
            if s.get("img_file_id") != up.file_id:
                s.img_file_id = up.file_id
                _reset_for_new_file()
            data = up.getvalue()
            try:
                validate_image(data, up.name)
                st.image(data, caption=f"{up.name} · {len(data) / 1024:.0f} KB", use_container_width=True)
                can_ocr = True
            except OCRError as e:
                s.img_error, can_ocr = e.message, False
            if can_ocr and engines and st.button("🔎 Extract text (OCR)", key="img_ocr_btn", type="primary"):
                try:
                    with st.spinner("Reading text from the image…"):
                        res = extract_text(data, up.name, prefer_hindi=s.lang == "hi")
                    s.ocr_text, s.ocr_meta, s.img_error = res.text[:MAX_CHARS], res, None
                    s.w_ocr_text = s.ocr_text
                    if not res.text.strip():
                        s.img_error = "No readable text was found in this image. Try a clearer, higher-resolution screenshot — or type the text below."
                except OCRError as e:
                    s.img_error = e.message
                st.rerun()
        else:
            if s.get("img_file_id"):
                s.img_file_id = None
                _reset_for_new_file()
        if s.img_error:
            html(f'<div class="notice err">⚠ {esc(s.img_error)}</div>')
        meta = s.ocr_meta
        if meta:
            conf = f" · confidence ≈ {meta.confidence:.0f}%" if meta.confidence is not None else ""
            html(f'<div class="notice info">✅ Extracted with {esc(meta.engine)} ({esc(meta.lang)}){conf}. OCR can make mistakes — review and correct the text before analyzing.</div>')
        s.setdefault("w_ocr_text", s.ocr_text)
        st.text_area("Extracted text (editable)", key="w_ocr_text", height=220, max_chars=MAX_CHARS, placeholder="Text from the image appears here — you can also type or paste text yourself.")
        if st.button("🧠 " + t("common.analyze"), key="img_analyze", type="primary"):
            text = s.w_ocr_text
            err = validate_text(text)
            if err:
                s.img_error = err
            else:
                with st.spinner(t("det.analyzing")):
                    s.img_result = analyze_and_save(text.strip(), "image", user)
                s.last_result, s.img_error = s.img_result, None
            st.rerun()
    with right:
        r = s.img_result
        html(result_panel(r, f'<div style="margin-top:12px;font-size:11px;color:var(--muted);font-family:var(--font-mono)">#{esc(r["public_id"])}</div>' if r and r.get("public_id") else ""))
        if r:
            render_actions(r.get("public_id"), user, "img")
