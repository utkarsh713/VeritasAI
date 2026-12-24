@echo off
REM One-click helper: creates the venv on first run, installs dependencies, starts VeritasAI.
cd /d "%~dp0"
if not exist venv (
  python -m venv venv || (echo Python 3.10+ is required & pause & exit /b 1)
  call venv\Scripts\activate
  python -m pip install --upgrade pip
  pip install -r requirements.txt
) else (
  call venv\Scripts\activate
)
if not exist .env copy .env.example .env >nul
streamlit run app.py
