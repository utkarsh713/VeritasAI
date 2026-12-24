import json

import pytest

from core.chatbot_engine import ChatbotEngine
from core.news_engine import NewsEngine, relative_time
from core.trainer import train
import pandas as pd

RSS = b'''<?xml version="1.0"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>
<item><title>Test &amp; headline</title><link>https://ex.com/a</link><description>&lt;p&gt;Body &lt;b&gt;text&lt;/b&gt;&lt;/p&gt;</description>
<pubDate>Mon, 21 Dec 2026 08:00:00 GMT</pubDate><media:thumbnail url="https://ex.com/i.jpg"/></item>
<item><title>Bad link</title><link>javascript:alert(1)</link><media:thumbnail url="data:image/png;base64,xx"/></item></channel></rss>'''


def test_rss_parsing_is_safe():
    items = NewsEngine.parse_feed(RSS, "BBC", "general")
    assert items[0]["title"] == "Test & headline" and items[0]["description"] == "Body text" and items[0]["image"] == "https://ex.com/i.jpg"
    assert items[1]["url"] is None and items[1]["image"] is None            # javascript:/data: URLs dropped


def test_xxe_blocked():
    evil = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><rss><channel><item><title>&x;</title></item></channel></rss>'
    with pytest.raises(Exception):
        NewsEngine.parse_feed(evil, "x", "general")


def test_offline_news_is_labelled_sample(monkeypatch):
    import requests
    def boom(*a, **k): raise requests.ConnectionError("offline")
    monkeypatch.setattr(requests, "get", boom)
    r = NewsEngine().fetch("technology", force=True)
    assert r.mode == "sample" and not r.live and r.articles and all(a["sample"] for a in r.articles)
    assert all(a["source"] == "Sample data" and a["publishedAt"] is None for a in r.articles)   # never attributed to real outlets


def test_newsapi_used_when_key_and_errors_fall_through(monkeypatch):
    import requests, dataclasses
    from config.settings import get_settings
    import core.news_engine as ne
    eng = NewsEngine(); eng.s = dataclasses.replace(get_settings(), news_api_key="k")
    class Resp:
        status_code = 200
        def json(self): return {"status": "ok", "articles": [{"title": "Hello - BBC", "source": {"name": "BBC"}, "url": "https://b.c/x", "urlToImage": None,
                                "description": "<b>d</b>", "publishedAt": "2026-12-21T08:00:00Z"}, {"title": "[Removed]"}]}
    seen = {}
    def fake(url, params=None, timeout=None, headers=None):
        seen.update(headers=headers, params=params); return Resp()
    monkeypatch.setattr(requests, "get", fake)
    r = eng.fetch("general", force=True, country="gb")
    assert r.mode == "newsapi" and r.live and r.articles[0]["title"] == "Hello" and seen["headers"]["X-Api-Key"] == "k" and seen["params"]["country"] == "gb"
    assert "apiKey" not in seen["params"]                                      # key never in the URL
    class Bad(Resp):
        status_code = 401
        def json(self): return {"status": "error", "message": "apiKeyInvalid"}
    monkeypatch.setattr(requests, "get", lambda *a, **k: Bad() if "newsapi" in a[0] else (_ for _ in ()).throw(requests.ConnectionError()))
    r2 = eng.fetch("sports", force=True)
    assert r2.mode == "sample" and any("apiKeyInvalid" in n for n in r2.notes)


def test_relative_time():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    assert relative_time("2026-12-21T11:55:00Z", now) == "5m ago" and relative_time("2026-12-21T09:00:00Z", now) == "3h ago"
    assert relative_time("garbage") == "Recent"


def test_chatbot_fallback_and_intents():
    import dataclasses
    c = ChatbotEngine()
    c.s = dataclasses.replace(c.s, gemini_api_key="", anthropic_api_key="")
    r = c.respond("hi"); assert r.mode == "fallback" and "VERA" in r.text and "Offline" in r.note
    assert "risk" in c.respond("How does the detector work?").text.lower()
    assert "Alt News" in c.respond("which sources are trusted").text
    assert c.respond("This is a test").text == c.respond("zzz qqq").text      # 'hi' inside 'this' no longer triggers greeting
    ctx = {"verdict": "FAKE", "fake_probability": 80.0, "score_type": "heuristic", "red_flags": ["x"], "explanation": ["why"]}
    assert "FAKE" in c.respond("why was this article flagged?", context=ctx).text
    assert "Alt News" in c.respond("trusted sources please", context=ctx).text   # result NOT forced onto unrelated questions
    assert c.respond("   ").text


def test_chatbot_api_failure_falls_back(monkeypatch):
    import dataclasses, requests
    from config.settings import get_settings
    c = ChatbotEngine(); c.s = dataclasses.replace(get_settings(), anthropic_api_key="sk-test")
    monkeypatch.setattr(requests, "post", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("down")))
    r = c.respond("hello there")
    assert r.mode == "fallback" and "unavailable" in r.note
    class OK:
        status_code = 200
        def json(self): return {"content": [{"type": "text", "text": "online answer"}]}
    captured = {}
    def ok(url, headers=None, json=None, timeout=None):
        captured.update(json=json, headers=headers); return OK()
    monkeypatch.setattr(requests, "post", ok)
    r = c.respond("explain", history=[{"role": "assistant", "content": "hi"}, {"role": "user", "content": "explain"}], context={"verdict": "FAKE", "explanation": []})
    assert r.mode == "online" and r.text == "online answer" and captured["json"]["messages"][0]["role"] == "user"
    assert "FAKE" in captured["json"]["system"]


def test_training_pipeline_no_leakage_and_reload(tmp_path):
    real = ["The ministry announced a new budget on Monday, officials said in a statement about infrastructure spending %d." % i for i in range(30)]
    fake = ["SHOCKING secret cure EXPOSED, they don't want you to know this miracle trick number %d, share before deleted!!!" % i for i in range(30)]
    df = pd.DataFrame({"text": real + fake + real[:5], "label": [0] * 30 + [1] * 30 + [0] * 5})      # 5 exact duplicates
    m = train(df, model_path=tmp_path / "m.joblib", metrics_path=tmp_path / "m.json", dataset_name="unit-test-fixture")
    assert m["duplicates_removed"] == 5 and m["n_train"] + m["n_test"] == 60 and 0 <= m["accuracy"] <= 100
    assert json.loads((tmp_path / "m.json").read_text())["seed"] == 42
    from core.ml_engine import MLEngine
    eng = MLEngine(tmp_path / "m.joblib", tmp_path / "m.json")
    assert eng.available and eng.predict_fake_probability(fake[0]) > eng.predict_fake_probability(real[0])
    assert MLEngine(tmp_path / "missing.joblib", tmp_path / "x.json").available is False
    (tmp_path / "bad.joblib").write_bytes(b"not a model")
    assert MLEngine(tmp_path / "bad.joblib", tmp_path / "x.json").available is False        # corrupt file never crashes


def test_hybrid_mode_marks_score_type(tmp_path):
    from core.detector import FakeNewsDetector
    from core.ml_engine import MLEngine
    real = ["The ministry announced a new budget on Monday, officials said in a statement about spending %d." % i for i in range(30)]
    fake = ["SHOCKING secret cure EXPOSED they don't want you to know number %d share before deleted!!!" % i for i in range(30)]
    train(pd.DataFrame({"text": real + fake, "label": [0] * 30 + [1] * 30}), model_path=tmp_path / "m.joblib", metrics_path=tmp_path / "m.json")
    d = FakeNewsDetector(ml=MLEngine(tmp_path / "m.joblib", tmp_path / "m.json"))
    r = d.analyze(fake[3])
    assert r["score_type"] == "hybrid" and r["ml_probability_fake"] is not None and r["verdict"] == "FAKE"

