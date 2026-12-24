"""Image → text (OCR) for screenshots of news articles.

* Accepts only PNG / JPEG, ≤ 5 MB, ≤ 25 megapixels; validates magic bytes and decodes with Pillow before OCR.
* Works fully **in memory** – uploaded images are never written to disk or the database.
* Engine: Tesseract (via pytesseract).  EasyOCR is used instead only if it is installed and Tesseract is not.
* If no OCR engine exists the caller gets a clear :class:`OCRError`; the user can still type the text manually.
"""
from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass
from typing import List, Optional

from PIL import Image, ImageOps, UnidentifiedImageError

from config.settings import get_settings

log = logging.getLogger(__name__)
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 25_000_000
ALLOWED_EXT = {".png", ".jpg", ".jpeg"}
SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")
OCR_TIMEOUT = 40


class OCRError(Exception):
    def __init__(self, message: str, kind: str = "error"):
        super().__init__(message)
        self.message, self.kind = message, kind


@dataclass
class OCRResult:
    text: str
    engine: str
    confidence: Optional[float]
    width: int
    height: int
    lang: str


def validate_image(data: bytes, filename: str = "") -> Image.Image:
    """Return an opened (lazy) Pillow image or raise :class:`OCRError`."""
    if not data:
        raise OCRError("The uploaded file is empty.", "invalid")
    if len(data) > MAX_BYTES:
        raise OCRError(f"The image is too large ({len(data) / 1048576:.1f} MB). The limit is {MAX_BYTES // 1048576} MB.", "too_large")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if filename and ext not in ALLOWED_EXT:
        raise OCRError("Unsupported file type. Please upload a PNG or JPG/JPEG image.", "unsupported")
    if not data.startswith(SIGNATURES):
        raise OCRError("This file is not a valid PNG or JPEG image.", "invalid")
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ("PNG", "JPEG"):
            raise OCRError("Unsupported image format. Please upload a PNG or JPG/JPEG image.", "unsupported")
        w, h = img.size
        if w * h > MAX_PIXELS:
            raise OCRError("The image dimensions are too large. Please upload a smaller screenshot.", "too_large")
        if w < 20 or h < 20:
            raise OCRError("The image is too small to contain readable text.", "invalid")
        img.verify()                                   # integrity check (consumes the file object)
        return Image.open(io.BytesIO(data))            # reopen for actual use
    except OCRError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError, ValueError):
        raise OCRError("The image is corrupted or could not be read.", "invalid")


def _prepare(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", img.size, "white")
        rgba = img.convert("RGBA")
        bg.paste(rgba, mask=rgba.split()[-1])
        img = bg
    img = ImageOps.autocontrast(img.convert("L"))
    w, h = img.size
    if w < 1200:                                       # small screenshots OCR better when enlarged
        scale = min(2.5, 1600 / max(w, 1))
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    return img


def clean_ocr_text(raw: str) -> str:
    lines = []
    for ln in (raw or "").replace("\x0c", "\n").splitlines():
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if len(re.findall(r"[A-Za-z0-9\u0900-\u097F]", ln)) >= 2:
            lines.append(ln)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _tesseract_langs() -> List[str]:
    import pytesseract
    try:
        return list(pytesseract.get_languages(config=""))
    except Exception:
        return []


def available_engines() -> List[str]:
    out: List[str] = []
    try:
        import pytesseract
        cmd = get_settings().tesseract_cmd
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
        pytesseract.get_tesseract_version()
        out.append("tesseract")
    except Exception:
        pass
    try:
        import easyocr  # noqa: F401
        out.append("easyocr")
    except Exception:
        pass
    return out


def extract_text(data: bytes, filename: str = "", prefer_hindi: bool = False) -> OCRResult:
    img = validate_image(data, filename)
    prepared = _prepare(img)
    engines = available_engines()
    if not engines:
        raise OCRError("No OCR engine is installed on this server. Install Tesseract (see README) — or type/paste the text manually below.", "no_engine")
    err: Optional[Exception] = None
    if "tesseract" in engines:
        import pytesseract
        langs = _tesseract_langs()
        lang = "eng+hin" if prefer_hindi and "hin" in langs else "eng"
        try:
            d = pytesseract.image_to_data(prepared, lang=lang, config="--psm 3", output_type=pytesseract.Output.DICT, timeout=OCR_TIMEOUT)
            confs = [float(c) for c, t in zip(d["conf"], d["text"]) if str(t).strip() and float(c) >= 0]
            text = clean_ocr_text(pytesseract.image_to_string(prepared, lang=lang, config="--psm 3", timeout=OCR_TIMEOUT))
            return OCRResult(text, "tesseract", round(sum(confs) / len(confs), 1) if confs else None, *img.size, lang)
        except RuntimeError as exc:                     # pytesseract raises RuntimeError on timeout
            raise OCRError("Text extraction took too long. Try a smaller or clearer image.", "timeout") from exc
        except Exception as exc:
            err = exc
            log.warning("Tesseract failed: %s", type(exc).__name__)
    if "easyocr" in engines:
        try:
            import easyocr
            import numpy as np
            reader = easyocr.Reader(["en", "hi"] if prefer_hindi else ["en"], gpu=False, verbose=False)
            parts = reader.readtext(np.array(prepared), detail=1, paragraph=False)
            text = clean_ocr_text("\n".join(p[1] for p in parts))
            conf = round(100 * sum(p[2] for p in parts) / len(parts), 1) if parts else None
            return OCRResult(text, "easyocr", conf, *img.size, "en+hi" if prefer_hindi else "en")
        except Exception as exc:
            err = exc
    raise OCRError("Text extraction failed. Please try a clearer image or enter the text manually.", "error") from err
