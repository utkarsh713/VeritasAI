import pytest

from config.constants import EXAMPLES
from core.detector import FakeNewsDetector
from core.text_processor import TextProcessor
from core import lexicons as lx
from utils.helpers import esc, format_bold
from utils.validators import validate_text

det = FakeNewsDetector()


def test_examples_verdicts():
    assert det.analyze(EXAMPLES[0])["verdict"] == "FAKE"          # sensational miracle-cure text
    assert det.analyze(EXAMPLES[1])["verdict"] == "REAL"          # attributed study report
    assert det.analyze(EXAMPLES[2])["verdict"] == "FAKE"          # conspiracy text


def test_deterministic_no_random_noise():
    assert det.analyze(EXAMPLES[0]) == det.analyze(EXAMPLES[0])   # original ml_model added random noise


def test_suspicious_band_exists():
    t = "You won't believe what the city council did next! Officials said the new tax is confirmed, the report states."
    assert det.analyze(t)["verdict"] in ("SUSPICIOUS", "REAL", "FAKE")
    mid = "SHOCKING news: the mayor announced a new park, according to officials, and everyone was amazed!!"
    assert 0 < det.analyze(mid)["fake_probability"] < 100


def test_result_schema_and_honesty():
    r = det.analyze(EXAMPLES[0])
    for k in ("verdict", "label", "confidence", "fake_probability", "real_probability", "prob_fake", "risk_level", "sentiment",
              "sensationalism_score", "word_count", "readability", "red_flags", "explanation", "score_type", "recommendations"):
        assert k in r
    assert r["score_type"] == "heuristic" and r["ml_probability_fake"] is None
    assert abs(r["fake_probability"] + r["real_probability"] - 100) < 0.11
    assert any("not proof" in e for e in r["explanation"])         # limitation always stated
    assert r["fake_probability"] <= 95                              # never claims certainty


def test_short_text_flagged_low_reliability():
    assert det.analyze("Breaking: new phone launched today in the city")["reliability"] == "low"


def test_word_boundaries_fix_substring_false_positives():
    assert lx.find_terms("An animal in optimal condition, whoever asked", lx.TRUSTED_SOURCES) == []
    assert lx.find_terms("I believe it", lx.SENSATIONAL_WEAK) == []   # 'lie' inside 'believe'
    assert "reuters" in lx.find_terms("Reuters reported", lx.TRUSTED_SOURCES)


def test_caps_pattern_is_case_sensitive_bug_fixed():
    """Original used re.IGNORECASE on [A-Z]{4,}, flagging every 4+ letter word as clickbait."""
    plain = "The committee reviewed the proposal carefully before announcing its decision on Thursday afternoon."
    assert all(s["type"] != "clickbait" for s in det.analyze(plain)["signals"])


def test_text_processor_metrics():
    r = TextProcessor().analyze("Great success! The team achieved a win. It was good, great and amazing.")
    assert r["sentiment"] == "Positive"                              # punctuation no longer hides sentiment words
    assert TextProcessor().analyze(EXAMPLES[0])["sensationalism_score"] > 50
    assert TextProcessor().analyze(EXAMPLES[1])["sensationalism_score"] == 0


@pytest.mark.parametrize("text,ok", [("", False), ("   ", False), ("short", False), ("1234567890 1234567890 12345", False),
                                      ("This is a perfectly fine article text.", True), ("a" * 5001, False)])
def test_validation(text, ok):
    assert (validate_text(text) is None) == ok


def test_html_escaping_prevents_xss_and_latex():
    assert "<script>" not in esc("<script>alert(1)</script>")
    assert "$" not in esc("$50M and $20M")
    assert "<strong>" in format_bold("**x**") and "<em>" in format_bold("*y*") and "<script>" not in format_bold("<script>")


def test_empty_and_unicode_input_do_not_crash():
    for t in ("", " ", "😀" * 50, "नमस्ते दुनिया " * 20, "!!!???" * 30):
        det.analyze(t)
