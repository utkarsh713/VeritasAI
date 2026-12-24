
"""Runtime configuration for VeritasAI.

Everything configurable comes from environment variables (optionally loaded
from a local ``.env`` file). No secrets are hard-coded anywhere.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _get(name: str, default="") -> str:
    """Read configuration from environment variables or Streamlit secrets."""
    value = os.environ.get(name)
    if value is not None and value.strip():
        return value

    try:
        value = st.secrets.get(name, default)
    except StreamlitSecretNotFoundError:
        value = default

    return str(value) if value is not None else str(default)



def _bool(name: str, default: bool) -> bool:
    raw = _get(name, "")
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(_get(name, str(default)) or default)
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(_get(name, str(default)) or default)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # --- External APIs -------------------------------------------------
    news_api_key: str
    anthropic_api_key: str
    anthropic_model: str
    gemini_api_key: str
    gemini_model: str
    secret_key: str

    # --- MySQL (primary database) --------------------------------------
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    db_url: str
    db_connect_timeout: int
    db_fallback_sqlite: bool
    sqlite_path: Path

    # --- ML ------------------------------------------------------------
    model_path: Path
    metrics_path: Path
    ml_weight: float

    # --- Misc ----------------------------------------------------------
    news_country: str
    news_cache_seconds: int
    log_level: str

    # --- Accounts / security ------------------------------------------
    app_env: str
    base_url: str
    session_hours: int
    remember_days: int
    bcrypt_rounds: int
    max_login_failures: int
    lockout_minutes: int
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_from: str
    smtp_ssl: bool

    # --- Optional integrations ----------------------------------------
    factcheck_api_key: str
    tesseract_cmd: str
    support_email: str

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def is_development(self) -> bool:
        return self.app_env != "production"

    @property
    def has_news_api(self) -> bool:
        return bool(self.news_api_key)

    @property
    def has_anthropic(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    env = _get

    return Settings(
        # External APIs
        news_api_key=env("NEWS_API_KEY", "").strip(),
        anthropic_api_key=env("ANTHROPIC_API_KEY", "").strip(),
        anthropic_model=env(
            "ANTHROPIC_MODEL", "claude-sonnet-5-5"
        ).strip(),
        gemini_api_key=env("GEMINI_API_KEY", "").strip(),
        gemini_model=env(
            "GEMINI_MODEL", "gemini-2.5-flash"
        ).strip(),

        secret_key=env(
            "SECRET_KEY", ""
        ).strip() or "veritasai-dev-only-change-me",

        # MySQL
        db_host=env("DB_HOST", "127.0.0.1").strip(),
        db_port=_int("DB_PORT", 3306),
        db_user=env("DB_USER", "root").strip(),
        db_password=env("DB_PASSWORD", ""),
        db_name=env("DB_NAME", "veritasai").strip(),
        db_url=env("DB_URL", "").strip(),
        db_connect_timeout=_int("DB_CONNECT_TIMEOUT", 5),
        db_fallback_sqlite=_bool("DB_FALLBACK_SQLITE", True),
        sqlite_path=BASE_DIR / env(
            "SQLITE_PATH", "data/veritasai_fallback.db"
        ),

        # ML
        model_path=BASE_DIR / env(
            "MODEL_PATH", "models/fake_news_model.joblib"
        ),
        metrics_path=BASE_DIR / env(
            "METRICS_PATH", "models/model_metrics.json"
        ),
        ml_weight=min(1.0, max(0.0, _float("ML_WEIGHT", 0.6))),

        # Misc
        news_country=env("NEWS_COUNTRY", "in").strip().lower() or "in",
        news_cache_seconds=_int("NEWS_CACHE_SECONDS", 300),
        log_level=env("LOG_LEVEL", "INFO").strip().upper(),

        # Accounts / security
        app_env=env("APP_ENV", "development").strip().lower(),
        base_url=env(
            "APP_BASE_URL", "http://localhost:8501"
        ).strip().rstrip("/"),
        session_hours=_int("SESSION_HOURS", 12),
        remember_days=_int("REMEMBER_DAYS", 30),
        bcrypt_rounds=max(4, min(15, _int("BCRYPT_ROUNDS", 12))),
        max_login_failures=_int("MAX_LOGIN_FAILURES", 5),
        lockout_minutes=_int("LOCKOUT_MINUTES", 15),

        smtp_host=env("SMTP_HOST", "").strip(),
        smtp_port=_int("SMTP_PORT", 587),
        smtp_user=env("SMTP_USER", "").strip(),
        smtp_password=env("SMTP_PASSWORD", ""),
        smtp_from=env("SMTP_FROM", "").strip(),
        smtp_ssl=_bool("SMTP_SSL", False),

        # Optional integrations
        factcheck_api_key=env(
            "GOOGLE_FACTCHECK_API_KEY", ""
        ).strip(),
        tesseract_cmd=env("TESSERACT_CMD", "").strip(),
        support_email=env("SUPPORT_EMAIL", "").strip(),
    )
