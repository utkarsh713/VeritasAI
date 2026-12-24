# Upgrade notes — VeritasAI v2 → v3 (multi-user)

## Inspection of the existing project (before any change)
* Single-user Streamlit app, fixed top navbar, no accounts; `detections` table unscoped (every query global). Entry point `app.py`; modules `core/*`, `utils/*`, `views/*`, `components/*`.
* **Preserved unchanged in behaviour:** heuristic engine and thresholds (55 / 30 %, 5-95 % clamp, <30-word warning, deterministic), optional TF-IDF + Logistic Regression training/hybrid mode,
  URL extractor + all SSRF protections (`core/url_extractor.py` untouched), NewsAPI → RSS → labelled sample news, `run_id` idempotency, MySQL + SQLite fallback + retry, VERA online/offline modes, ticker, voice input, CSV export.
* **Existing issues found and fixed:** analytics/history queries had no owner filter (now impossible to run without `user_id`); the app had no auth gate; Streamlit's sidebar toggle was hidden by my earlier "hide header" CSS (would have broken mobile navigation — fixed);
  HTML compaction glued wrapped words together; chat attached the last detection to *every* online VERA question (now only when relevant).
* **Bugs caught by the new tests while building:** PDF export crashed on any text containing an ellipsis (“…”); non-string cookie values crashed session restore. Both fixed and covered by tests.

## What was added
| Request | Implementation | Verification |
|---|---|---|
| Landing page | `views/landing.py` (hero, tagline, features, how it works, why, CTAs, footer, EN/HI switch) | AppTest + browser screenshot |
| Register / Login / Forgot / Reset | `auth/*` — bcrypt, policy, validation, duplicate check, lockout, generic errors, single-use 30-min reset tokens (hash only), SMTP or dev-log delivery | 40+ unit tests, AppTest, **real browser** (register→login→reload→logout→reload) on MySQL |
| Sessions / logout / “remember me” | server-side sessions + `veritas_session` cookie component; revalidated every 2 min; logout & password reset revoke | unit + browser (cookie 30 d, cleared on logout, session row deleted) |
| User-wise DB | tables `users, bookmarks, feedback, password_reset_tokens` (+ `user_sessions, login_attempts, schema_migrations`), `detections.user_id` via versioned migration; legacy rows untouched and unassigned | migration tested on SQLite fixture **and on the real MySQL DB from the previous release** |
| Authorization | mandatory `user_id` in every user-data query; admin flag only via server script and re-read from DB | `tests/test_isolation.py` (A vs B), UI isolation test, gate tests for every page |
| SaaS UI | new palette via the original CSS variables, sidebar, top bar (search → history, alerts, profile menu), cards, badges, dark/light theme, responsive (mobile drawer verified) | screenshots desktop/light+Hindi/mobile |
| Dashboard / Analytics | personal, real data only, empty states; daily/weekly/monthly, risk, sentiment, topics, category-by-verdict | tests + screenshots |
| Image Analyzer | upload validation, Tesseract OCR (EasyOCR fallback), editable text, analyze; images never stored | real Tesseract OCR test, validation tests |
| Fact Check Hub | Google Fact Check Tools client, curated credibility labels, trusted-site search, news search; three evidence types kept separate; nothing invented without a key | parser/API/no-key tests, browser screenshot |
| My History / Bookmarks / Feedback | filters (verdict, dates, sort, search), pagination, details, CSV, delete one, clear all with confirmation | isolation + UI tests |
| PDF report | ReportLab, all requested fields + disclaimer | tests inspect PDF content |
| EN/HI | `utils/i18n.py` (150 keys, parity + placeholder tests); Hindi text flagged unreliable | tests + light/Hindi screenshot |
| Settings / Profile | profile, password change, language, theme, region, alerts, voice language, DB/API status (no secrets), reconnect | UI tests |
| VERA | full page + floating widget, mode indicator, context only when relevant | tests |

## What was NOT verified (cannot be done in the build sandbox)
Windows execution; Tesseract on Windows (Linux Tesseract 5 was tested for real); a real SMTP server (mocked); Google Fact Check / NewsAPI / RSS / Anthropic live calls (mocked, no internet);
microphone/voice; Hindi OCR (no `hin` language data was installed); HTTPS cookie behaviour.
