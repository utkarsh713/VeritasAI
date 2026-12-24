# VeritasAI — Multi-user AI Fake News Detection Platform (Streamlit)

**Verify. Analyze. Trust.** — language-based fake-news risk analysis with accounts, a personal dashboard, live news, URL / image analysis,
a Fact Check Hub, PDF reports, bookmarks, feedback, English/Hindi UI and the VERA assistant. Python + Streamlit + **MySQL**.

> **Honesty note.** VeritasAI estimates *risk from language patterns*; it cannot verify facts. A **REAL** verdict is never proof an article is true,
> a **FAKE** verdict is never proof it is false. Without a trained model the score is labelled **“HEURISTIC RISK SCORE – NOT A TRAINED MODEL”**.
> No accuracy figure is shown unless a model was trained and evaluated on your dataset. Hindi text is flagged as *unreliable* (the engine is English-only).

---
## 1. Quick start on Windows

Requirements: **Python 3.10+**, **MySQL 8 / MariaDB** (MySQL Installer, XAMPP or WAMP), optional **Tesseract OCR** (for the Image Analyzer).

```bat
:: 1. extract VeritasAI.zip and open the folder
cd VeritasAI

:: 2. virtual environment + dependencies
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt

:: 3. configuration
copy .env.example .env
notepad .env          :: set DB_USER / DB_PASSWORD / SECRET_KEY at minimum

:: 4. (optional) create/upgrade the database tables and verify the connection
python scripts\init_db.py

:: 5. run
streamlit run app.py
```
Open **http://localhost:8501** → *Create Account* → log in. (`run_windows.bat` automates steps 2-5.)

### Run in VS Code
1. *File → Open Folder…* → the `VeritasAI` folder. 2. `Ctrl+Shift+P` → **Python: Select Interpreter** → `venv\Scripts\python.exe`.
3. Open the terminal (`Ctrl+\``) — it activates the venv — then run `streamlit run app.py`.

## 2. MySQL setup
1. Start MySQL (XAMPP: *Start* next to MySQL; MySQL Installer: the service starts automatically).
2. Put the credentials in `.env` (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`).
3. On start the app creates the database (if your user may `CREATE`; otherwise run `CREATE DATABASE veritasai CHARACTER SET utf8mb4;`),
   then applies the **versioned migrations** automatically. Recommended dedicated user:
   ```sql
   CREATE USER 'veritas'@'localhost' IDENTIFIED BY 'a-strong-password';
   GRANT ALL ON veritasai.* TO 'veritas'@'localhost';
   ```
4. **MySQL down?** The app keeps running on a local SQLite file, shows a yellow warning on every page and a **Retry database connection** button
   (also in *Settings*). Set `DB_FALLBACK_SQLITE=false` to disable; then sign-in/saving are unavailable until MySQL is back. Fallback data is not auto-copied to MySQL.

### Upgrading an existing VeritasAI database (previous release)
Just start the new version. Migration **v2** adds `users`, `user_sessions`, `login_attempts`, `bookmarks`, `feedback`, `password_reset_tokens`, `schema_migrations`
and a nullable `detections.user_id`. Nothing is dropped or rewritten. Old detections keep `user_id = NULL` (“legacy”): they are **not assigned to any user**, ordinary users
cannot see them, and an administrator can view them read-only (*Admin → Legacy records*). Re-running is harmless.

## 3. Environment variables (`.env`)
| Variable | Purpose | Required |
|---|---|---|
| `DB_HOST` `DB_PORT` `DB_USER` `DB_PASSWORD` `DB_NAME` | MySQL connection | yes (or use SQLite fallback) |
| `DB_FALLBACK_SQLITE` | `true` = fall back to SQLite when MySQL is down | no (default true) |
| `SECRET_KEY` | keys content-hashes / throttling hashes — **set a long random value** | recommended |
| `APP_ENV` | `development` (default) or `production` (disables dev reset-link logging) | no |
| `APP_BASE_URL` | public URL placed in password-reset e-mails | for e-mail reset |
| `SESSION_HOURS` / `REMEMBER_DAYS` | login lifetime (12 h) / “Remember me” lifetime (30 d) | no |
| `BCRYPT_ROUNDS` `MAX_LOGIN_FAILURES` `LOCKOUT_MINUTES` | password cost (12) / lock after 5 failures / for 15 min | no |
| `SMTP_HOST` `SMTP_PORT` `SMTP_USER` `SMTP_PASSWORD` `SMTP_FROM` `SMTP_SSL` | password-reset e-mail | optional |
| `NEWS_API_KEY` | NewsAPI.org (else public RSS feeds, else clearly-labelled sample data) | optional |
| `ANTHROPIC_API_KEY` `ANTHROPIC_MODEL` | online VERA (else offline rule-based mode) | optional |
| `GOOGLE_FACTCHECK_API_KEY` | real fact-check results in the Fact Check Hub | optional |
| `TESSERACT_CMD` | path to `tesseract.exe` if not on PATH | optional |
| `SUPPORT_EMAIL` | shown on Help & Support | optional |

Secrets live only in `.env` (git-ignored) and are never displayed in the UI — *Settings → System status* shows only “configured / not configured”.

## 4. Accounts & security
* **Register / Login / Logout / Forgot password** with bcrypt (cost 12, salted; SHA-256 pre-hash so long passwords are not truncated). Passwords are never stored or logged in plain text.
* Password policy: 8–128 chars, a letter and a number, not a common password, must not contain the e-mail name.
* Login errors are identical for unknown e-mail and wrong password; failed attempts are throttled per e-mail (5 failures → 15 min lock; applies to unknown e-mails too).
* **Sessions:** the browser cookie holds only a random 256-bit token; the server stores its SHA-256 hash with an expiry (12 h, or 30 days with *Remember me*) and re-validates it every 2 minutes.
  A page refresh keeps you logged in; Logout and password reset revoke the server-side session. Cookie is `SameSite=Lax` (and `Secure` on HTTPS) — **serve the app over HTTPS in production**.
* **Authorization is enforced in the database layer:** every history, analytics, bookmark, feedback, export, PDF and delete query requires and filters on the logged-in `user_id`
  (the keyword is mandatory, so an unscoped query cannot be written by accident). Hiding sidebar buttons is *not* relied upon; each page re-checks authentication.
* **Admin:** there is no way to become admin from the web. On the server: `python scripts\make_admin.py you@example.com` (`--revoke` to undo). The Admin page re-reads `is_admin` from the database on every render.
* Other protections: HTML-escaping of all dynamic output, SQLAlchemy bound parameters, upload validation (type, magic bytes, size, pixel count), SSRF-hardened URL fetching (private/loopback/metadata IPs blocked at validation, on every redirect and at connect time), CSV-injection-safe export, XXE-safe RSS parsing.

### Password reset
1. *Forgot password?* → enter the e-mail. The answer is always the same (“If an account exists…”), so existence is not revealed. Max 3 requests/hour per e-mail.
2. A token (256-bit random, **stored only as a hash**, valid **30 minutes**, **single use**, older tokens invalidated) is created and a link `APP_BASE_URL/?reset_token=…` is delivered:
   * **SMTP configured** → e-mailed to the account address.
   * **No SMTP, `APP_ENV=development`** → the link is written to the **server console and `data/dev_reset_links.log`** only (never shown in the web page). The developer copies it from there.
   * **No SMTP, `APP_ENV=production`** → the page says reset-by-e-mail is not configured. An administrator can create a one-time link from the server shell: `python scripts\create_reset_link.py user@example.com`.
3. Setting a new password consumes the token, signs the user out everywhere and clears login throttling. A password can never be changed with only an e-mail address.

## 5. Application pages
Dashboard · News Detector (text, voice, example) · Live News · URL Analyzer · **Image Analyzer** · **Fact Check Hub** · My History · Analytics · Bookmarks · VERA AI Assistant · Settings · Help & Support (· Admin).
* **Detector:** deterministic heuristic score (≥55 % FAKE, ≥30 % SUSPICIOUS, else REAL; always clamped 5-95 %); *short text (<30 words)* → low-reliability warning; non-English → “unreliable”. If `models/fake_news_model.joblib` exists the result is **Hybrid** (trained model + heuristics) automatically.
* **Under every result:** bookmark, **PDF report** (ReportLab: ID, date, source, excerpt, verdict, risk, confidence, metrics, red flags, explanation, next steps, model mode, disclaimer), feedback (correct / incorrect / report + comment).
* **Image Analyzer:** PNG/JPG ≤ 5 MB → preview → OCR → **edit the text** → analyze. Processed in memory, **never stored**.
* **Fact Check Hub:** (1) language-based estimate, (2) *real* external evidence via Google Fact Check Tools (needs `GOOGLE_FACTCHECK_API_KEY`; otherwise it says it is unavailable and shows nothing invented), (3) source-credibility category (curated list, orientation only) + trusted-site search links.
* **Language:** *Settings → Language* switches navigation, labels, buttons and messages between English and हिन्दी. Detector explanations and VERA's answers stay English; Hindi text analysis is **not validated** and is flagged unreliable.
* **Theme:** dark (default) / light, saved per user. **Notifications:** the bell lists real live headlines (never sample data).

### Image Analyzer — install Tesseract (Windows)
1. Download the installer from the *UB Mannheim Tesseract* build, install it (tick **Hindi** under “Additional language data” if you want Hindi OCR).
2. Either add `C:\Program Files\Tesseract-OCR` to PATH or set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `.env`. Restart the app.
Without Tesseract the page says so and you can still type/paste text. (EasyOCR is used automatically if it is installed instead: `pip install easyocr` — large download.)

## 6. Optional: train a real model
```bat
python scripts\train_model.py --fake-csv data\Fake.csv --real-csv data\True.csv --text-col text
python scripts\train_model.py --data data\news.csv --text-col text --label-col label
```
TF-IDF + Logistic Regression, seed 42, stratified split, de-duplicated **before** splitting, vectorizer fitted on train only, publisher boilerplate stripped; reports accuracy/precision/recall/F1/confusion matrix
(held-out split of *your* data only) and saves `models/fake_news_model.joblib` + `models/model_metrics.json`. The app then runs in Hybrid mode and shows the measured metrics. Only load model files you trained yourself.

## 7. Tests
```bat
pip install -r requirements-dev.txt
python -m pytest tests -q
:: including the real MySQL integration test:
set TEST_MYSQL_URL=mysql+pymysql://user:password@127.0.0.1:3306/veritasai_test
python -m pytest tests -q
```
153 tests: detector/NLP, **authentication** (hashing, policy, lockout, enumeration safety, sessions, reset tokens, SMTP), **user isolation**, **migration from the previous release**, storage on SQLite + MySQL, SSRF protection,
OCR (real Tesseract), PDF, fact-check parsing, i18n parity, news/RSS, VERA, training pipeline and AppTest UI flows (register → login → analyze → bookmark → feedback → history → settings → logout).

## 8. Layout
```
app.py                 entry point                         auth/        security, authentication service, session+cookie glue, login/register/reset pages, SMTP
config/                settings (env), constants           views/       landing, dashboard, analyzer, url, image, factcheck, history, analytics, bookmarks, vera, settings, help, admin, news, about
core/                  detector, NLP, ML, news, url_extractor (SSRF-safe), chatbot, factcheck, trainer
components/            shell (sidebar/top bar), result cards/actions, charts, chatbot widget, ticker, voice, particles
utils/                 schema, migrations, storage (+accounts_store), image_ocr, report_generator, i18n, validators, helpers, ui
assets/css/            style.css (original design system) + streamlit.css + saas.css (new theme) + light.css
scripts/               init_db, train_model, make_admin, create_reset_link        tests/  models/  data/  .streamlit/config.toml
```
(The folder is `views/`, not `pages/`: a `pages/` folder makes Streamlit add its own automatic sidebar menu and would bypass the login gate.)

## 9. Known limitations
* Not run on Windows by the author (developed/tested on Linux); only cross-platform, wheel-based dependencies are used. Tesseract, SMTP, Google Fact Check, NewsAPI/RSS and Anthropic calls need real credentials/internet and were verified with mocks only.
* “Remember me” relies on a JavaScript-set cookie (Streamlit cannot set HttpOnly cookies) — keep the app free of third-party scripts and use HTTPS.
* Registration reveals whether an e-mail is already registered (standard trade-off); login and reset do not.
* The Terms & Conditions text is a placeholder — replace it with your own before public use. There is no e-mail verification step for new accounts.
* The PDF uses a Latin-1 font: Hindi script / emoji in the analysed text are omitted from the PDF (a note says so).
* Streamlit re-runs the script on interaction; the character counter updates when the text box loses focus or on Ctrl+Enter.
