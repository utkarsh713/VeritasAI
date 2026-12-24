import threading
import http.server
import socketserver

import pytest

import core.url_extractor as ux
from core.url_extractor import ExtractionError, extract_article, fetch_article, is_public_ip, validate_url

BLOCKED = ["http://localhost/", "http://127.0.0.1/", "http://[::1]/", "http://10.0.0.5/", "http://192.168.1.1/", "http://172.16.0.1/",
           "http://169.254.169.254/latest/meta-data/", "http://2130706433/", "http://0x7f.0.0.1/", "http://0.0.0.0/",
           "http://[::ffff:127.0.0.1]/", "http://100.64.0.1/", "http://user:pw@example.com/", "ftp://example.com/", "file:///etc/passwd",
           "javascript:alert(1)", "http://example.com:22/", "http://example.com:3306/", "http://intranet.local/", "http://internal/", "", "   "]


@pytest.mark.parametrize("url", BLOCKED)
def test_blocked_urls(url):
    with pytest.raises(ExtractionError):
        validate_url(url)


def test_ip_classification():
    assert is_public_ip("8.8.8.8") and not is_public_ip("10.1.1.1") and not is_public_ip("::ffff:10.0.0.1") and not is_public_ip("garbage")


def test_connect_time_guard_blocks_even_if_validation_bypassed(monkeypatch):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(b"<p>secret</p>")
        def log_message(self, *a): pass
    srv = socketserver.TCPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(ux, "validate_url", lambda u: u)         # simulate a validation bypass / DNS rebinding
        with pytest.raises(ExtractionError) as e:
            fetch_article(f"http://127.0.0.1:{srv.server_address[1]}/")
        assert e.value.kind == "blocked"
    finally:
        srv.shutdown()


def test_redirect_to_private_address_is_blocked(monkeypatch):
    import requests
    calls = []
    def fake_get(self, url, **kw):
        calls.append(url)
        r = requests.Response(); r.status_code = 302; r.headers["Location"] = "http://169.254.169.254/latest/meta-data/"; r._content = b""; r.url = url
        return r
    monkeypatch.setattr(requests.Session, "get", fake_get)
    monkeypatch.setattr(ux, "_resolve", lambda host, port: ["93.184.216.34"] if host == "news.example.com" else ["169.254.169.254"])
    with pytest.raises(ExtractionError) as e:
        fetch_article("https://news.example.com/story")
    assert e.value.kind == "blocked" and len(calls) == 1


HTML = """<html><head><title>x</title><meta property="og:title" content="Big Story"></head><body><nav>Home About Contact</nav>
<article><h1>Big Story</h1><p>The Reserve Bank of India kept interest rates unchanged on Friday, officials said in a statement in Mumbai.</p>
<p>Analysts had expected the decision, according to a Reuters poll published earlier this week by the agency.</p>
<script>var a="<p>script text must never appear in the article body at all</p>"</script>
<div class="share-buttons"><p>Share this on Twitter and Facebook and WhatsApp right now friends</p></div></article><footer>© all rights reserved</footer></body></html>"""


def test_extraction_removes_noise():
    title, body, paywall = extract_article(HTML)
    assert title == "Big Story" and "Reserve Bank" in body and "Reuters" in body
    assert "script text" not in body and "Share this" not in body and "Home About" not in body and not paywall


def test_paywall_and_empty_detection():
    pw = "<html><body><article><p>Teaser sentence that is long enough to count as a paragraph here.</p></article><div>Subscribe to continue reading this article</div></body></html>"
    assert extract_article(pw)[2] is True
    assert extract_article("<html><body></body></html>")[1] == ""
