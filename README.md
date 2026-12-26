# 🔍 VeritasAI — AI-Powered Fake News Intelligence Platform

\<p align="center">
&#x20; \<img src="[https://capsule-render.vercel.app/api?type=waving&color=0:101827,50:172554,100:06B6D4&height=220&section=header&text=VeritasAI&fontSize=65&fontColor=FFFFFF&fontAlignY=38&desc=Verify.%20Analyze.%20Trust.&descAlignY=60&animation=fadeIn](https://capsule-render.vercel.app/api?type=waving\&color=0:101827,50:172554,100:06B6D4\&height=220\&section=header\&text=VeritasAI\&fontSize=65\&fontColor=FFFFFF\&fontAlignY=38\&desc=Verify.%20Analyze.%20Trust.\&descAlignY=60\&animation=fadeIn)" width="100%" />
\</p>

\<p align="center">
&#x20; \<strong>Turning information overload into informed decisions.\</strong>
&#x20; \<br/>
&#x20; An intelligent news analysis platform combining Machine Learning, NLP, source intelligence, and AI-assisted explanations.
\</p>

\<p align="center">
&#x20; \<img src="[https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge\&logo=python\&logoColor=white)" />
&#x20; \<img src="[https://img.shields.io/badge/Streamlit-Application-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white](https://img.shields.io/badge/Streamlit-Application-FF4B4B?style=for-the-badge\&logo=streamlit\&logoColor=white)" />
&#x20; \<img src="[https://img.shields.io/badge/Database-MySQL%20%7C%20SQLite-4479A1?style=for-the-badge&logo=mysql&logoColor=white](https://img.shields.io/badge/Database-MySQL%20%7C%20SQLite-4479A1?style=for-the-badge\&logo=mysql\&logoColor=white)" />
&#x20; \<img src="[https://img.shields.io/badge/Machine%20Learning-NLP-8B5CF6?style=for-the-badge](https://img.shields.io/badge/Machine%20Learning-NLP-8B5CF6?style=for-the-badge)" />
\</p>

\<p align="center">
&#x20; \<a href="[https://github.com/utkarsh713/VeritasAI](https://github.com/utkarsh713/VeritasAI)">
&#x20;   \<img src="[https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge\&logo=github)" />
&#x20; \</a>
&#x20; \<a href="[https://github.com/utkarsh713](https://github.com/utkarsh713)">
&#x20;   \<img src="[https://img.shields.io/badge/Developer-Utkarsh%20Barnwal-0A66C2?style=for-the-badge&logo=github](https://img.shields.io/badge/Developer-Utkarsh%20Barnwal-0A66C2?style=for-the-badge\&logo=github)" />
&#x20; \</a>
&#x20; \<img src="[https://komarev.com/ghpvc/?username=utkarsh713&repo=VeritasAI&style=for-the-badge&color=0891B2&label=REPOSITORY+VIEWS](https://komarev.com/ghpvc/?username=utkarsh713\&repo=VeritasAI\&style=for-the-badge\&color=0891B2\&label=REPOSITORY+VIEWS)" />
\</p>

---

## 🌐 About VeritasAI

**VeritasAI** is a multi-user AI-powered fake news detection and news intelligence platform designed to help users examine suspicious news, analyze information patterns, and explore supporting evidence.

Built with Python and Streamlit, the platform combines Natural Language Processing, machine learning, heuristic risk analysis, external fact-checking integrations, and an AI-powered assistant in one application.

It provides more than a simple fake-or-real classification. Users can analyze text, investigate URLs, extract text from images, explore live news, generate PDF reports, and maintain their own analysis history.

> **Important:** VeritasAI provides risk estimates and analytical assistance. It does not guarantee that a news article is true or false. Always verify important claims using multiple reliable sources.

---

## ✨ Key Features

\<table>
\<tr>
\<td width="50%">

### 🧠 Intelligent News Detection

Analyze news content using NLP, heuristic risk scoring, and an optional trained machine learning model.

\</td>
\<td width="50%">

### 🌐 URL Intelligence

Examine article URLs, extract readable content, and analyze the extracted text with SSRF-aware request protections.

\</td>
\</tr>
\<tr>
\<td width="50%">

### 🖼️ Image Analysis & OCR

Upload PNG/JPG images, extract text using OCR, edit the extracted content, and analyze it.

\</td>
\<td width="50%">

### 📰 Live News Intelligence

Explore live headlines through NewsAPI or RSS integrations, with clearly identified fallback sample data.

\</td>
\</tr>
\<tr>
\<td width="50%">

### 🔎 Fact Check Hub

Combine language-based analysis with Google Fact Check Tools when the required API integration is configured.

\</td>
\<td width="50%">

### 🤖 VERA AI Assistant

An integrated conversational assistant for platform guidance and news-analysis questions, with an offline fallback mode.

\</td>
\</tr>
\<tr>
\<td width="50%">

### 📊 Personal Analytics

Explore analysis history, activity insights, verdict distribution, and saved results.

\</td>
\<td width="50%">

### 📄 PDF Intelligence Reports

Generate downloadable reports containing verdicts, risk information, explanations, red flags, and recommended next steps.

\</td>
\</tr>
\</table>

### More Platform Capabilities

- 🔐 Individual account registration, login, logout, and password recovery.
- 👤 User-specific analysis history and data isolation.
- 🔖 Bookmark important analysis results.
- 💬 Submit feedback on analysis results.
- 📈 Dashboard with visual insights and activity summaries.
- 🌙 Dark and light themes.
- 🌍 English and Hindi interface navigation.
- 🔔 News notification ticker.
- ⚙️ User settings and system status.
- 🛡️ Admin-only management interface.
- 📤 Export and download supported analysis information.

---

## 🧠 How VeritasAI Works

\<p align="center">
&#x20; \<img src="[https://img.shields.io/badge/INPUT-News%20Text%20%7C%20URL%20%7C%20Image-0F766E?style=for-the-badge](https://img.shields.io/badge/INPUT-News%20Text%20%7C%20URL%20%7C%20Image-0F766E?style=for-the-badge)" />
\</p>

```mermaid
flowchart TD
    A["User Input"] --> B{"Input Type"}
    B --> C["News Text"]
    B --> D["Article URL"]
    B --> E["News Image"]
    C --> F["Text Processing & NLP"]
    D --> G["Safe URL Validation & Extraction"]
    E --> H["OCR Text Extraction"]
    G --> F
    H --> F
    F --> I["Heuristic Risk Analysis"]
    I --> J["Optional Trained ML Model"]
    J --> K["Risk & Verdict Generation"]
    K --> L["Explanation and Red Flags"]
    L --> M["Dashboard, History & PDF Report"]
    M --> N["User Feedback & Bookmarks"]
```

### Detection Methodology

VeritasAI uses a rule-based heuristic scoring engine and can automatically use a trained model when a compatible model file is available.

| Risk Score       | Verdict    |
| ---------------- | ---------- |
| 55% and above    | FAKE       |
| 30% to below 55% | SUSPICIOUS |
| Below 30%        | REAL       |

The score is clamped to a defined range. Very short text receives a low-reliability warning. Non-English input is flagged as unreliable because the current detection engine is English-focused.

**Model modes:**

- Heuristic mode: Uses deterministic language-pattern analysis.
- Hybrid mode: Combines the heuristic engine with the locally trained ML model.

No universal accuracy percentage is claimed. Measured performance is displayed only when a model has been trained and evaluated on an appropriate dataset.

---

## 🛠️ Technology Stack

\<p align="center">
&#x20; \<img src="[https://skillicons.dev/icons?i=python,streamlit,mysql,sqlite,sklearn,html,css,git,github,vscode](https://skillicons.dev/icons?i=python,streamlit,mysql,sqlite,sklearn,html,css,git,github,vscode)" />
\</p>

| Category              | Technologies                          |
| --------------------- | ------------------------------------- |
| Language              | Python                                |
| Application Framework | Streamlit                             |
| Database              | MySQL, SQLite                         |
| ORM                   | SQLAlchemy                            |
| Data Processing       | Pandas, NumPy                         |
| Machine Learning      | Scikit-learn                          |
| NLP                   | TF-IDF, text preprocessing            |
| Classification        | Logistic Regression                   |
| Visualizations        | Plotly / application chart components |
| OCR                   | Tesseract OCR, optional EasyOCR       |
| PDF Generation        | ReportLab                             |
| Authentication        | bcrypt, secure token-based sessions   |
| News Sources          | NewsAPI, RSS feeds                    |
| Fact Checking         | Google Fact Check Tools API           |
| AI Integration        | Optional Anthropic API for VERA       |
| Testing               | Pytest, Streamlit AppTest             |

---

## 🏗️ Application Modules

| Module         | Responsibility                                 |
| -------------- | ---------------------------------------------- |
| Authentication | Registration, login, logout, password recovery |
| Dashboard      | User overview and analysis statistics          |
| News Detector  | Text-based fake-news risk analysis             |
| Live News      | News headlines and RSS integration             |
| URL Analyzer   | Article extraction and URL analysis            |
| Image Analyzer | OCR and image-based text analysis              |
| Fact Check Hub | External evidence and source intelligence      |
| My History     | User-specific analysis records                 |
| Analytics      | Charts and activity insights                   |
| Bookmarks      | Saved analysis results                         |
| VERA Assistant | AI-assisted conversational interface           |
| Settings       | Theme, language, account and system settings   |
| Admin          | Restricted administrative tools                |

---

## 🔐 Security & Privacy

Security is an important part of the VeritasAI architecture.

- Password hashing using bcrypt.
- Password policy enforcement.
- Login throttling and temporary account lockout.
- Random session tokens with server-side hashed storage.
- Session expiration and logout revocation.
- User-scoped database queries for private records.
- Role-based access to administrative functionality.
- SQLAlchemy bound parameters.
- HTML escaping of dynamic output.
- SSRF-aware URL validation, redirect checks, and connection-time protections.
- Upload type, size, and image validation.
- CSV injection protection.
- XML external entity protections in RSS parsing.
- API credentials stored in environment variables rather than application code.

**Deployment recommendation:** Use HTTPS, strong secrets, restricted database permissions, and properly configured production environment variables.

---

## 🚀 Getting Started

### Prerequisites

Install the following before running VeritasAI:

- Python 3.10 or higher.
- MySQL 8 or MariaDB.
- Git.
- VS Code (recommended).
- Tesseract OCR (optional, for image analysis).

### 1. Clone the Repository

```bash
git clone https://github.com/utkarsh713/VeritasAI.git
cd VeritasAI
```

### 2. Create a Virtual Environment

**Windows PowerShell:**

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the example environment file:

```powershell
copy .env.example .env
```

Open `.env` and configure the database credentials and application secrets.

### 5. Configure MySQL

Start your MySQL service and configure the database settings in `.env`.

Example:

```env
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=veritasai
DB_FALLBACK_SQLITE=true
```

You can initialize or verify the database using:

```bash
python scripts/init_db.py
```

The application applies versioned database migrations automatically during startup.

If MySQL is unavailable, the application can use its local SQLite fallback when enabled. A visible warning identifies the active storage mode.

### 6. Run the Application

```bash
streamlit run app.py
```

Open:

```text
http://localhost:8501
```

Create an account and log in to access the application dashboard.

---

## ⚙️ Environment Configuration

The project provides an `.env.example` file containing the supported configuration options.

| Variable                   | Purpose                              |
| -------------------------- | ------------------------------------ |
| `DB_HOST`                  | MySQL server host                    |
| `DB_PORT`                  | MySQL server port                    |
| `DB_USER`                  | Database username                    |
| `DB_PASSWORD`              | Database password                    |
| `DB_NAME`                  | Database name                        |
| `DB_FALLBACK_SQLITE`       | Enable SQLite fallback               |
| `SECRET_KEY`               | Application security secret          |
| `APP_ENV`                  | Development or production mode       |
| `APP_BASE_URL`             | Application base URL                 |
| `SESSION_HOURS`            | Session lifetime                     |
| `REMEMBER_DAYS`            | Remember-me lifetime                 |
| `SMTP_HOST`                | SMTP server                          |
| `SMTP_USER`                | SMTP username                        |
| `SMTP_PASSWORD`            | SMTP password                        |
| `NEWS_API_KEY`             | Optional NewsAPI integration         |
| `ANTHROPIC_API_KEY`        | Optional VERA AI integration         |
| `GOOGLE_FACTCHECK_API_KEY` | Optional fact-check integration      |
| `TESSERACT_CMD`            | Optional Tesseract executable path   |
| `SUPPORT_EMAIL`            | Support contact displayed in the app |

Never commit your real `.env` file or API keys.

---

## 🧪 Machine Learning: Train Your Own Model

VeritasAI supports an optional TF-IDF and Logistic Regression classification model.

You can train it using your own labelled news dataset.

### Using Fake.csv and True.csv

```bash
python scripts/train_model.py --fake-csv data/Fake.csv --real-csv data/True.csv --text-col text
```

### Using a Custom Dataset

```bash
python scripts/train_model.py --data data/news.csv --text-col text --label-col label
```

The training pipeline includes:

- Text preprocessing.
- Duplicate removal before dataset splitting.
- Stratified train/test splitting.
- TF-IDF feature extraction.
- Logistic Regression classification.
- Accuracy, precision, recall, and F1 reporting.
- Confusion matrix generation.
- Model and metrics export.

The trained model is saved under:

```text
models/
├── fake_news_model.joblib
└── model_metrics.json
```

The application automatically detects a compatible trained model and switches to Hybrid mode.

---

## 🧪 Testing

Install development dependencies:

```bash
pip install -r requirements-dev.txt
```

Run the test suite:

```bash
python -m pytest tests -q
```

For the optional MySQL integration test:

```powershell
$env:TEST_MYSQL_URL="mysql+pymysql://user:password@127.0.0.1:3306/veritasai_test"
python -m pytest tests -q
```

The repository documents tests covering authentication, user isolation, database storage, migrations, URL security, OCR, PDF generation, fact-check parsing, news feeds, VERA, ML training, and application UI flows.

---

## 📁 Project Structure

```text
VeritasAI/
│
├── app.py
├── requirements.txt
├── requirements-dev.txt
├── .env.example
├── README.md
│
├── auth/
│   ├── login
│   ├── register
│   ├── password_reset
│   └── session
│
├── components/
│   ├── shell
│   ├── chatbot
│   ├── ticker
│   └── result components
│
├── config/
│   ├── settings
│   └── constants
│
├── core/
│   ├── detector
│   ├── NLP
│   ├── machine learning
│   ├── news
│   ├── URL extraction
│   ├── fact checking
│   └── chatbot
│
├── views/
│   ├── dashboard
│   ├── analyzer
│   ├── news
│   ├── url_analyzer
│   ├── image_analyzer
│   ├── factcheck
│   ├── history
│   ├── analytics
│   ├── bookmarks
│   ├── vera
│   ├── settings
│   └── admin
│
├── utils/
│   ├── storage
│   ├── schema
│   ├── migrations
│   ├── image_ocr
│   ├── report_generator
│   ├── validators
│   ├── i18n
│   └── helpers
│
├── assets/
│   └── css/
│       ├── style.css
│       ├── saas.css
│       ├── streamlit.css
│       └── light.css
│
├── scripts/
│   ├── init_db.py
│   ├── train_model.py
│   ├── make_admin.py
│   └── create_reset_link.py
│
├── tests/
├── models/
├── data/
└── .streamlit/
    └── config.toml
```

---

## ⚠️ Important Notes & Limitations

- VeritasAI is an analytical assistance tool, not a definitive fact-verification authority.
- The heuristic detector does not represent a trained model's accuracy.
- Hindi news analysis is not validated by the current English-focused detection engine.
- NewsAPI, RSS, SMTP, Google Fact Check, Tesseract, and AI integrations require their respective configurations.
- External integrations may be unavailable without internet access or valid credentials.
- SQLite fallback data is stored separately and is not automatically copied into MySQL.
- Configure the application's placeholder Terms & Conditions before public deployment.
- Use HTTPS and review production security settings before exposing the application publicly.

---

## 🗺️ Future Improvements

Potential directions for future development:

- Multilingual fake-news analysis.
- More advanced transformer-based NLP models.
- Improved evidence retrieval and claim matching.
- Additional trusted-source integrations.
- Better explainability and model evaluation.
- Enhanced deployment and monitoring.
- More comprehensive accessibility and mobile layouts.

---

## 👨‍💻 Developer

\<p align="center">
&#x20; \<img src="[https://capsule-render.vercel.app/api?type=rect&color=0:172554,100:0891B2&height=3](https://capsule-render.vercel.app/api?type=rect\&color=0:172554,100:0891B2\&height=3)" width="100%" />
\</p>

\<h3 align="center">Utkarsh Barnwal\</h3>

\<p align="center">
&#x20; BCA (Honours with Research) | Computer Science\<br/>
&#x20; Software Development • AI/ML • Java • Python
\</p>

\<p align="center">   \<a href="[https://github.com/utkarsh713](https://github.com/utkarsh713)">     \<img src="[https://img.shields.io/badge/GitHub-Profile-181717?style=for-the-badge&logo=github](https://img.shields.io/badge/GitHub-Profile-181717?style=for-the-badge\&logo=github)" />   \</a>   \<a href="[https://www.linkedin.com/in/utkarsh-barnwal-1a711b33a/](https://www.linkedin.com/in/utkarsh-barnwal-1a711b33a/)">     \<img src="[https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge\&logo=linkedin)" />   \</a>   \<a href="[https://utkarsh713.github.io/Portfolio/](https://utkarsh713.github.io/Portfolio/)">     \<img src="[https://img.shields.io/badge/Portfolio-Visit-0891B2?style=for-the-badge&logo=google-chrome&logoColor=white](https://img.shields.io/badge/Portfolio-Visit-0891B2?style=for-the-badge\&logo=google-chrome\&logoColor=white)" />   \</a> \</p>

\<p align="center">   📧 utkarshbaranwal\@gmail.com \</p>

---

\<p align="center">   \<strong>Built with curiosity, code, and a commitment to responsible technology.\</strong>   \<br/>\<br/>   ⭐ If you find VeritasAI interesting, consider giving the repository a star!   \<br/>\<br/>   \<sub>VeritasAI — Verify. Analyze. Trust.\</sub> \</p>
