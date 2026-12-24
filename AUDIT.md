# VeritasAI — Project Audit (original Flask ZIP)

**Archive:** `VeritasAI_FakeNewsDetection.zip` → 15 files, ~130 KB. Everything was read: `app.py`, `requirements.txt`, `.env.example`, `Procfile`, `start.sh`, `README.md`,
`utils/{ml_model,fake_detector,text_processor,news_fetcher,ai_chat,ai_assistant,analytics}.py`, and `templates/index.html` (2 110 lines: ~1 080 CSS, ~410 HTML, ~610 JS).
**Not in the ZIP:** trained model (`models/*.pkl`), any dataset, `static/`, `data/analytics.json`, favicon.

## Architecture found
Flask serves one SPA page (`index.html`) with 5 sections (Detector, Live News, Dashboard, URL Analyzer, History), a ticker, notification popup, VERA chat widget, particles; JS calls
`/api/detect`, `/api/news`, `/api/analyze-url`, `/api/stats`, `/api/history`, `/api/chat`.

## Findings
### Features that were fake / simulated
| # | Finding | Where |
|---|---|---|
| 1 | Every prediction had `random.uniform` noise added → same text could get different verdicts | `ml_model.py` |
| 2 | Hard-coded “94.7 % accuracy”, precision/recall, “40 000+ training articles” — no model, dataset or evaluation exists | `ml_model.py`, `ai_chat.py`, UI, README |
| 3 | Dashboard stats = `random.randint` + fixed offsets (+2 547 …), random trending topics, random daily trend, random categories | `app.py`, `analytics.py` |
| 4 | “Live” news = hard-coded 2024 mock articles attributed to Reuters/BBC/NDTV, images from `picsum.photos`, shown as live | `news_fetcher.py` |
| 5 | Ticker / notifications drawn from hard-coded or random lists, labelled BREAKING | `index.html` JS |
| 6 | History kept in an in-memory list (lost on restart); URL analyses were not recorded | `app.py` |
### Dead / unused code
* `fake_detector.py` (3-verdict engine with signals/recommendations), `ai_assistant.py` (Anthropic integration), `analytics.py` (JSON store) were **never imported** by `app.py`.
* `requirements.txt` listed textblob, nltk, gunicorn — unused.
### Bugs
| # | Bug |
|---|---|
| 7 | `fake_detector`: `[A-Z]{4,}` compiled with `re.IGNORECASE` → matches *every* 4-letter+ word, inflating the clickbait score of all text |
| 8 | Trusted-source/indicator matching by substring: `"ani"`, `"pti"`, `"who"`, `"lie"`, `"hi"`, `"ai"` fire inside ordinary words |
| 9 | Sentiment words not stripped of punctuation (`"success,"` missed); readability had no numeric output |
| 10 | Chatbot: once any detection existed, *every* message returned the detection summary; intent matching by substring |
| 11 | Nav: active class removed but never re-applied; news tabs “India”/“AI & Tech”/“Politics” mapped to duplicate or wrong categories |
| 12 | URL analyzer: regex tag-stripping kept `<script>`/`<style>` text and skipped the first 50 words; bare `except:`; `hash()` non-deterministic IDs |
| 13 | Verdict range only FAKE/REAL in the live path; confidences clamped 15-95 regardless of evidence |
### Security
| # | Issue |
|---|---|
| 14 | **SSRF**: `/api/analyze-url` fetched any URL (localhost, 169.254.169.254, private nets) |
| 15 | **XSS**: article titles, previews, extracted text and errors inserted with `innerHTML` unescaped |
| 16 | `debug=True`, `host=0.0.0.0` (Werkzeug debugger), default hard-coded `SECRET_KEY` |
| 17 | Pickle-based model loading of an arbitrary path with no warning |

## How each is resolved
See `FEATURE_MAPPING.md`. In short: deterministic unified detector; honest heuristic/ML labelling; reproducible training pipeline; MySQL persistence; real analytics only;
real news (NewsAPI → RSS → labelled sample); SSRF-safe extraction; all dynamic HTML escaped; word-boundary lexicons; ALL-CAPS regex fixed; chatbot intents fixed; no debug server.
