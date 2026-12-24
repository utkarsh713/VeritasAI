"""Test environment: unreachable MySQL port + temp SQLite → exercises the fallback path; no API keys."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp(prefix="veritas_test_")
os.environ.update({"DB_HOST": "127.0.0.1", "DB_PORT": "1", "DB_CONNECT_TIMEOUT": "1", "DB_USER": "x", "DB_PASSWORD": "x",
                   "DB_FALLBACK_SQLITE": "true", "SQLITE_PATH": str(Path(_tmp) / "test.db"), "NEWS_API_KEY": "", "GEMINI_API_KEY": "", "ANTHROPIC_API_KEY": "",
                   "MODEL_PATH": str(Path(_tmp) / "none.joblib"), "METRICS_PATH": str(Path(_tmp) / "none.json"), "DB_URL": "", "BCRYPT_ROUNDS": "4", "APP_ENV": "development", "SMTP_HOST": "", "SMTP_FROM": "", "GOOGLE_FACTCHECK_API_KEY": "",
                   "APP_BASE_URL": "http://localhost:8501", "MAX_LOGIN_FAILURES": "5", "LOCKOUT_MINUTES": "15"})


import uuid
import pytest


from tests.helpers import unique_email  # noqa: E402


@pytest.fixture
def store():
    from utils.storage import Storage
    return Storage(force_sqlite=True)


@pytest.fixture
def make_user(store):
    from auth import authentication as A

    def _mk(name="Test User", password="Str0ngPass!"):
        email = unique_email()
        assert A.register(store, name, email, password, password, True).ok
        return store.get_user_by_email(email)["id"], email, password
    return _mk
