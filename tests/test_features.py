import io
import shutil
from datetime import datetime

import pytest
from PIL import Image, ImageDraw, ImageFont

from core import factcheck as fc
from utils import image_ocr as ocr
from utils.i18n import T, tr
from utils.report_generator import DISCLAIMER, build_report, pdf_safe


# ── images / OCR ───────────────────────────────────────────────────────────
def _png(text="Reserve Bank keeps interest rates unchanged", size=(1100, 160), fmt="PNG") -> bytes:
    img = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(img)
    font = None
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        try:
            font = ImageFont.truetype(path, 44); break
        except OSError:
            continue
    d.text((20, 40), text, fill="black", font=font or ImageFont.load_default())
    buf = io.BytesIO(); img.save(buf, fmt); return buf.getvalue()


@pytest.mark.skipif("tesseract" not in ocr.available_engines(), reason="Tesseract not installed")
def test_real_ocr_extracts_text():
    res = ocr.extract_text(_png(), "shot.png")
    low = res.text.lower()
    assert res.engine == "tesseract" and "reserve" in low and "interest" in low and res.confidence and res.confidence > 50


def test_image_validation_rejects_bad_uploads():
    good = _png()
    ocr.validate_image(good, "a.png"); ocr.validate_image(_png(fmt="JPEG"), "a.jpg")
    cases = [(b"", "a.png", "empty"), (good, "a.gif", "Unsupported"), (good, "a.pdf", "Unsupported"), (b"GIF89a" + b"0" * 200, "a.png", "valid"),
             (b"not an image at all", "a.png", "valid"), (b"\x89PNG\r\n\x1a\n" + b"junk" * 50, "a.png", "corrupt"),
             (good + b"0" * (6 * 1024 * 1024), "a.png", "too large")]
    for data, name, frag in cases:
        with pytest.raises(ocr.OCRError) as e:
            ocr.validate_image(data, name)
        assert frag.lower() in e.value.message.lower(), (name, e.value.message)
    with pytest.raises(ocr.OCRError):
        ocr.validate_image(_png(size=(10, 10)), "tiny.png")


def test_huge_dimension_image_rejected():
    big = Image.new("1", (6000, 6000))                                         # 36 MP, tiny file when compressed
    buf = io.BytesIO(); big.save(buf, "PNG")
    with pytest.raises(ocr.OCRError) as e:
        ocr.validate_image(buf.getvalue(), "big.png")
    assert e.value.kind == "too_large"


def test_ocr_without_engine_gives_clear_error(monkeypatch):
    monkeypatch.setattr(ocr, "available_engines", lambda: [])
    with pytest.raises(ocr.OCRError) as e:
        ocr.extract_text(_png(), "a.png")
    assert e.value.kind == "no_engine" and "Tesseract" in e.value.message


def test_clean_ocr_text_drops_noise():
    assert ocr.clean_ocr_text("Hello   world\n|\n~\n\n\nSecond line here") == "Hello world\nSecond line here"


# ── PDF ───────────────────────────────────────────────────────────────────
ROW = {"public_id": "abc12345", "created_at": datetime(2026, 12, 21, 10, 0), "source": "image", "verdict": "FAKE", "confidence": 67.0, "fake_probability": 67.0,
       "risk_level": "HIGH", "sentiment": "Neutral", "sensationalism": 100, "word_count": 47, "readability": "Moderate", "topic": "Health", "score_type": "heuristic",
       "model_version": "heuristic-v2", "red_flags": ["9 sensational keywords"], "explanation": ["🚨 Sensational language <b>detected</b> & more"],
       "article_text": "SHOCKING <script>x</script> miracle cure! भारत & friends", "details": {"heuristic_score": 67.0, "flesch_score": 55.1, "reliability": "low",
       "recommendations": [{"icon": "🔍", "text": "Check Alt News"}]}}


def test_pdf_report_contents():
    pdf = build_report(ROW, user_name="Asha")
    assert pdf.startswith(b"%PDF-") and len(pdf) > 3000
    for needle in (b"abc12345", b"FAKE", b"Heuristic risk score - NOT a trained model", b"Prepared for", b"Asha", b"Sensational language", b"Check Alt News", b"short text"[:5]):
        assert needle.lower() in pdf.lower() or needle in pdf, needle
    assert DISCLAIMER.split(".")[0].encode() in pdf and b"omitted" in pdf                    # Hindi chars noted as omitted
    assert b"<script>" not in pdf                                                          # escaped, not interpreted


def test_pdf_hybrid_mode_and_minimal_row():
    r = {**ROW, "score_type": "hybrid", "details": {"ml_probability_fake": 91.2, "heuristic_score": 40}}
    assert b"Hybrid" in build_report(r) and b"91.2" in build_report(r)
    assert build_report({"public_id": "x", "verdict": "REAL", "created_at": None, "article_text": "", "preview": ""}).startswith(b"%PDF")


def test_pdf_safe_maps_punctuation_and_drops_emoji():
    assert pdf_safe("“Quote” — it’s 🚨 fine…")[0] == '"Quote" - it\'s fine...'
    assert pdf_safe("भारत")[1] is True


# ── fact check ────────────────────────────────────────────────────────────
PAYLOAD = {"claims": [{"text": "5G causes illness", "claimant": "Social post", "claimDate": "2025-01-02T00:00:00Z",
                       "claimReview": [{"publisher": {"name": "Alt News", "site": "altnews.in"}, "url": "https://www.altnews.in/x", "title": "No, 5G does not cause illness",
                                        "textualRating": "False", "languageCode": "en", "reviewDate": "2025-01-05T00:00:00Z"},
                                       {"publisher": {"name": "Odd", "site": "x.test"}, "url": "javascript:alert(1)", "title": "bad", "textualRating": "False"}]}]}


def test_factcheck_parsing_is_safe():
    cl = fc.parse_claims(PAYLOAD)
    assert len(cl) == 1 and cl[0]["publisher"] == "Alt News" and cl[0]["rating"] == "False" and cl[0]["credibility"] == "Recognised fact-checking organisation"
    assert fc.parse_claims({}) == []


def test_factcheck_without_key_is_unavailable_not_invented():
    r = fc.search_claims("5g causes illness")
    assert r.available is False and r.error == "no_key" and r.claims == []


def test_factcheck_api_paths(monkeypatch):
    import dataclasses, requests
    from config.settings import get_settings
    monkeypatch.setattr(fc, "get_settings", lambda: dataclasses.replace(get_settings(), factcheck_api_key="k"))
    class R:
        status_code = 200
        def json(self): return PAYLOAD
    seen = {}
    monkeypatch.setattr(requests, "get", lambda url, params=None, timeout=None, headers=None: (seen.update(headers=headers, params=params), R())[1])
    r = fc.search_claims("5G causes illness")
    assert r.available and len(r.claims) == 1 and seen["headers"]["X-Goog-Api-Key"] == "k" and "key" not in seen["params"]
    monkeypatch.setattr(requests, "get", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError()))
    assert fc.search_claims("5G causes illness").available is False
    assert fc.search_claims("ab").error == "too_short"


def test_source_credibility_and_links():
    assert fc.source_info("https://www.reuters.com/x")["category"] == "Established news outlet"
    assert fc.source_info("https://sub.snopes.com/y")["category"] == "Recognised fact-checking organisation"
    assert fc.source_info("https://random-blog.example/z")["category"] == "Unrated source"
    links = fc.site_search_links("a b&c")
    assert links and all(l["url"].startswith("https://www.google.com/search?q=") and "&c" not in l["url"].split("q=")[1].split("&")[0] for l in links)


# ── i18n ──────────────────────────────────────────────────────────────────
def test_translation_tables_complete_and_formatting():
    assert set(T["en"]) == set(T["hi"])
    assert all(T["hi"][k].strip() for k in T["hi"])
    assert tr("dash.welcome", "hi", name="आशा") == "वापसी पर स्वागत है, आशा" and tr("nope.key", "hi") == "nope.key" and tr("nav.dashboard", "fr") == "Dashboard"
    for k in T["en"]:
        assert T["en"][k].count("{") == T["hi"][k].count("{"), k                     # placeholders preserved


def test_hindi_text_is_flagged_unreliable():
    from core.detector import FakeNewsDetector
    r = FakeNewsDetector().analyze("भारत सरकार ने आज एक नई नीति की घोषणा की है जिससे किसानों को लाभ होगा और बहुत कुछ")
    assert r["language"] == "hi" and r["reliability"] == "unsupported" and r["language_warning"]
    assert FakeNewsDetector().analyze("Officials said the ministry confirmed the new policy on Monday in a statement.")["language"] == "en"


def test_chat_context_only_when_relevant():
    from core.chatbot_engine import context_is_relevant
    assert context_is_relevant("why was this article flagged?") and context_is_relevant("explain my result") and context_is_relevant("what are the red flags")
    assert not context_is_relevant("what are trusted news sources") and not context_is_relevant("hello") and not context_is_relevant("how does tf-idf work")
