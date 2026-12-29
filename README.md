<div align="center">

<img src="docs/readme/hero.svg" width="100%" alt="VeritasAI: Verify. Analyze. Trust.">

<br>  
 
[![Live Demo](https://img.shields.io/badge/▶_Live_Demo-Open_App-22d3ee?style=for-the-badge&labelColor=070d1f)](https://veritasai-ztiqjtmkufbmvsszxezqp3.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white&labelColor=070d1f)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white&labelColor=070d1f)](https://streamlit.io/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF_+_LogReg-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white&labelColor=070d1f)](https://scikit-learn.org/)

<p><a href="#-take-the-tour"><img src="docs/readme/btn-tour.svg" height="40" alt="Take the Tour"></a> <a href="#%EF%B8%8F-how-it-works"><img src="docs/readme/btn-how.svg" height="40" alt="How it Works"></a> <a href="#-inside-the-model"><img src="docs/readme/btn-model.svg" height="40" alt="The Model"></a><br><a href="#-run-it-locally"><img src="docs/readme/btn-run.svg" height="40" alt="Run it Locally"></a> <a href="#-faq"><img src="docs/readme/btn-faq.svg" height="40" alt="FAQ"></a> <a href="#-developer"><img src="docs/readme/btn-dev.svg" height="40" alt="Developer"></a></p>

</div>

<img src="docs/readme/divider.svg" width="100%" alt="">

> [!IMPORTANT]
> VeritasAI estimates **risk from writing patterns**. It does not check facts. A **REAL** verdict is not proof that a story is true, and a **FAKE** verdict is not proof that it is false.

## 🎯 Pick your path

<p align="center"><a href="https://veritasai-ztiqjtmkufbmvsszxezqp3.streamlit.app/"><img src="docs/readme/btn-demo.svg" height="40" alt="Live Demo"></a> <a href="#-take-the-tour"><img src="docs/readme/btn-tour.svg" height="40" alt="Take the Tour"></a> <a href="#-run-it-locally"><img src="docs/readme/btn-run.svg" height="40" alt="Run it Locally"></a> <a href="#-inside-the-model"><img src="docs/readme/btn-model.svg" height="40" alt="The Model"></a></p>

## 🎬 Take the tour

<div align="center">
<img src="docs/readme/landing.jpg" width="85%" alt="VeritasAI landing page">
<br><sub>👇 Click a panel to open it. Screenshots are from a local run.</sub>
</div>

<details open>
<summary><b>🔍 News Detector</b> — paste, speak or load an example</summary>
<br>
<img src="docs/readme/detector.jpg" width="100%" alt="News Detector showing a FAKE verdict">

Returns a verdict, a risk score, red flags, language metrics and a short explanation. You can bookmark it, download a PDF or send feedback.
</details>

<details>
<summary><b>📊 Dashboard</b> — your own activity at a glance</summary>
<br>
<img src="docs/readme/dashboard.jpg" width="100%" alt="Personal dashboard">
</details>

<details>
<summary><b>🖼️ Image Analyzer</b> — screenshot to text to verdict</summary>
<br>
<img src="docs/readme/image.jpg" width="100%" alt="Image Analyzer">

Reads the words with OCR and lets you correct them before analysis. It does **not** detect edited or AI-generated images.
</details>

<details>
<summary><b>🔎 Fact Check Hub</b> — language estimate and outside evidence, kept separate</summary>
<br>
<img src="docs/readme/factcheck.jpg" width="100%" alt="Fact Check Hub">

Published fact-checks need a Google Fact Check API key. Without one, the page says so.
</details>

<details>
<summary><b>🗂️ My History</b> — search, filter, export</summary>
<br>
<img src="docs/readme/history.jpg" width="100%" alt="History page">
</details>

<details>
<summary><b>✨ Everything else</b></summary>
<br>

| | Feature | | Feature |
|:--:|:--|:--:|:--|
| 🌐 | URL Analyzer with SSRF protection | 🤖 | VERA assistant (online or offline rules) |
| 📰 | Live news (NewsAPI, RSS or labelled sample data) | 🔖 | Bookmarks and feedback |
| 📈 | Analytics charts | 📄 | PDF reports and CSV export |
| 🌗 | Light and dark themes | 🇮🇳 | English and Hindi interface |
| 🔐 | Accounts and password reset | 🛡️ | Admin page |

</details>

<img src="docs/readme/divider.svg" width="100%" alt="">

## ⚙️ How it works

<img src="docs/readme/pipeline.svg" width="100%" alt="Text, URL and screenshot inputs are cleaned, scored by a hybrid engine and given a verdict">

<img src="docs/readme/meter.svg" width="100%" alt="REAL below 30 percent, SUSPICIOUS from 30 to below 55, FAKE from 55">

<details>
<summary><b>🧩 Show the architecture diagram</b> (zoom and pan supported)</summary>

```mermaid
flowchart TD
    U([User]):::ui --> S[Streamlit app.py]:::ui
    S --> A[auth: accounts and sessions]:::ui
    A --> V[views and components]:::ui
    V --> I[Input adapters: URL, OCR, voice]:::data
    I --> D[core/detector.py]:::data
    D --> M[TF-IDF + Logistic Regression]:::ml
    D --> H[Heuristic rules]:::ml
    M --> R[Verdict and explanation]:::ok
    H --> R
    R --> DB[(MySQL, SQLite fallback)]:::ok
    V -.-> X[News, Fact Check, AI chat, SMTP]:::ext
    classDef ui fill:#dbeafe,stroke:#1d4ed8,color:#0b1f4d
    classDef data fill:#cffafe,stroke:#0891b2,color:#0b1f4d
    classDef ml fill:#ede9fe,stroke:#7c3aed,color:#0b1f4d
    classDef ok fill:#dcfce7,stroke:#16a34a,color:#0b1f4d
    classDef ext fill:#ffedd5,stroke:#ea580c,color:#0b1f4d
```

</details>

## 🧠 Inside the model

The repository ships a trained model (`models/fake_news_model.joblib`), so the app runs in **Hybrid mode**. If the model cannot load, it falls back to rules only and says so.

| Accuracy | Precision | Recall | F1 |
|:--:|:--:|:--:|:--:|
| **94.92%** | **94.24%** | **94.38%** | **94.31%** |

<sub>TF-IDF + Logistic Regression on WELFake, 12,508 held-out articles (values from <code>models/model_metrics.json</code>). They describe the ML model alone, not the blended verdict.</sub>

<details>
<summary><b>⚠️ What these numbers do not mean</b></summary>
<br>

- They are **not** real-world fact-checking accuracy.
- The model leans on publisher style, so calm, well-written falsehoods can pass and honest posts in an unusual style can be flagged.
- The data is English and mostly US political news from around 2016–2017.
- Hindi text is flagged as unreliable.

</details>

<details>
<summary><b>🏋️ Train your own</b></summary>

```bash
python scripts/train_model.py --data data/news.csv --text-col text --label-col label
```

Label `1` or `fake` means fake. This **overwrites** the model and metrics files. Only load model files that you trust.

</details>

## 🚀 Run it locally

You need **Python 3.10+**. MySQL 8 or MariaDB is recommended (SQLite is the fallback). Tesseract is needed only for images.

<details open>
<summary><b>🪟 Windows PowerShell</b></summary>

```powershell
git clone https://github.com/utkarsh713/VeritasAI.git
cd VeritasAI
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env          # set DB_USER, DB_PASSWORD, SECRET_KEY
streamlit run app.py
```

</details>

<details>
<summary><b>🐧 Linux / 🍎 macOS</b></summary>

```bash
git clone https://github.com/utkarsh713/VeritasAI.git
cd VeritasAI
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit it
streamlit run app.py
```

</details>

<details>
<summary><b>🔑 Settings and API keys</b></summary>
<br>

| Variable | Used for |
|:--|:--|
| `DB_HOST` `DB_PORT` `DB_USER` `DB_PASSWORD` `DB_NAME` | MySQL |
| `SECRET_KEY` | **Set a long random value** |
| `APP_ENV` `APP_BASE_URL` | Use `production` and your public URL when deployed |
| `SMTP_*` | Password reset e-mail |
| `NEWS_API_KEY` | NewsAPI |
| `GOOGLE_FACTCHECK_API_KEY` | Fact Check Hub |
| `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` | Online VERA |
| `TESSERACT_CMD` | Path to Tesseract |

Never commit your `.env` file.

</details>

<details>
<summary><b>🧪 Tests</b></summary>

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

</details>

## 🔐 Security highlights

`bcrypt passwords` · `hashed session tokens` · `login lockout` · `per-user data queries` · `bound SQL parameters` · `SSRF-safe URL fetching` · `upload validation` · `HTML escaping`

## ❓ FAQ

<details><summary><b>Can it tell me if a story is true?</b></summary><br>No. It flags language patterns. Check important claims with reliable sources.</details>
<details><summary><b>Does it work without MySQL?</b></summary><br>Yes, with a local SQLite file and a warning. That data is not copied to MySQL later.</details>
<details><summary><b>Does it work without API keys?</b></summary><br>Yes. Analysis works; live services are limited or use clearly marked fallbacks.</details>
<details><summary><b>Are my uploaded images saved?</b></summary><br>No. The extracted text you analyze is saved to your history.</details>

## 🗺️ Roadmap

- [ ] Multilingual (Hindi) analysis
- [ ] Transformer-based model comparison
- [ ] Show which words influenced each verdict
- [ ] Better source verification
- [ ] Model monitoring

<img src="docs/readme/divider.svg" width="100%" alt="">

## 👨‍💻 Developer

<div align="center">

### Utkarsh Barnwal
BCA (Honours with Research), Computer Science

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github)](https://github.com/utkarsh713)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge)](https://www.linkedin.com/in/utkarsh-barnwal-1a711b33a/)
[![Portfolio](https://img.shields.io/badge/Portfolio-0891B2?style=for-the-badge)](https://utkarsh713.github.io/Portfolio/)

<p><a href="mailto:utkarshbaranwal@gmail.com"><img src="docs/readme/btn-mail.svg" height="40" alt="Email"></a></p>
<p><a href="https://github.com/utkarsh713/VeritasAI"><img src="docs/readme/btn-star.svg" height="40" alt="Star the repository"></a></p>
<p><a href="#-pick-your-path"><img src="docs/readme/btn-top.svg" height="40" alt="Back to top"></a></p>

</div>
