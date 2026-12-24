import dataclasses
import os

import pytest
from sqlalchemy import create_engine, text

from config.settings import get_settings
from core.detector import FakeNewsDetector
from utils.storage import Storage

det = FakeNewsDetector()
T1 = "SHOCKING miracle cure EXPOSED!!! Big Pharma BANNED this, share before it gets DELETED!!! Whistleblower reveals the truth they don't want you to know."
T2 = "According to a study published in a peer-reviewed journal, researchers at the university found exercise reduces heart disease risk, officials confirmed."
MYSQL_URL = os.environ.get("TEST_MYSQL_URL", "")


def run_suite(st, make_user):
    uid, _, _ = make_user()
    ok, pid = st.save_detection(T1, det.analyze(T1), user_id=uid, run_id=f"a1-{uid}", source="text")
    assert ok and pid
    ok2, pid2 = st.save_detection(T1, det.analyze(T1), user_id=uid, run_id=f"a1-{uid}")         # Streamlit rerun → no duplicate
    assert not ok2 and pid2 == pid and st.count_detections(user_id=uid) == 1
    st.save_detection(T2, det.analyze(T2), user_id=uid, run_id=f"a2-{uid}", source="url", source_url="https://example.com/x", title="Study")
    s = st.summary(user_id=uid)
    assert s["total"] == 2 and s["fake"] == 1 and s["real"] == 1
    assert st.count_detections(user_id=uid, verdict="FAKE") == 1 and st.count_detections(user_id=uid, search="peer-reviewed") == 1
    assert st.count_detections(user_id=uid, search="100%") == 0 and st.count_detections(user_id=uid, search="%") == 0   # wildcards escaped
    assert st.count_detections(user_id=uid, search="'; DROP TABLE detections;--") == 0 and st.count_detections(user_id=uid) == 2
    row = st.get_detection(pid, user_id=uid)
    assert row["article_text"] == T1 and isinstance(row["red_flags"], list) and row["verdict"] == "FAKE"
    assert st.list_detections(user_id=uid, limit=1)[0]["public_id"] != pid                       # newest first
    assert st.list_detections(user_id=uid, limit=1, newest_first=False)[0]["public_id"] == pid  # oldest first
    d = st.daily_counts(7, user_id=uid)
    assert len(d) == 7 and d[-1]["total"] == 2 and sum(x["total"] for x in d[:-1]) == 0
    assert st.weekly_counts(4, user_id=uid)[-1]["total"] == 2 and st.monthly_counts(3, user_id=uid)[-1]["total"] == 2
    assert sum(st.category_counts(user_id=uid).values()) == 2 and set(st.risk_counts(user_id=uid)) == {"LOW", "MEDIUM", "HIGH"}
    assert sum(st.sentiment_counts(user_id=uid).values()) == 2 and st.trending(user_id=uid) and st.theme_counts(user_id=uid)
    assert st.category_verdict_counts(user_id=uid)
    import datetime as dt
    today = dt.datetime.now(dt.timezone.utc).date()
    assert st.count_detections(user_id=uid, date_from=today, date_to=today) == 2
    assert st.count_detections(user_id=uid, date_from=today + dt.timedelta(days=1)) == 0
    assert st.delete_detection(pid, user_id=uid) and st.count_detections(user_id=uid) == 1
    assert st.clear_user_history(user_id=uid) == 1 and st.summary(user_id=uid)["total"] == 0


def test_sqlite_suite(store, make_user):
    run_suite(store, make_user)


def test_user_id_is_mandatory_and_validated(store):
    for bad in (None, 0, -1, "1", True):
        with pytest.raises(ValueError):
            store.count_detections(user_id=bad)
    with pytest.raises(TypeError):
        store.count_detections()            # keyword is required – no accidental unscoped query


def test_unicode_roundtrip(store, make_user):
    uid = make_user()[0]
    t = "भारत में चुनाव: सरकार ने कहा 🇮🇳 — “quoted” text with emoji 😀 and enough words to be valid input."
    ok, pid = store.save_detection(t, det.analyze(t), user_id=uid, run_id=f"u1-{uid}")
    assert store.get_detection(pid, user_id=uid)["article_text"] == t


def test_mysql_down_falls_back_to_sqlite_with_visible_status():
    s = Storage()
    assert s.status.backend == "sqlite" and s.status.fallback and s.status.ok
    assert s.status.mysql_error and "MySQL" in s.status.mysql_error


def test_no_database_at_all_degrades_gracefully():
    s = Storage(settings=dataclasses.replace(get_settings(), db_fallback_sqlite=False))
    assert not s.ok and s.status.backend == "none"
    assert s.save_detection(T1, det.analyze(T1), user_id=1) == (False, None)
    assert s.summary(user_id=1)["total"] == 0 and s.list_detections(user_id=1) == [] and s.clear_user_history(user_id=1) == 0


def test_migration_from_previous_release_keeps_old_rows_and_hides_them(tmp_path):
    """A database created by the previous (no-accounts) release is upgraded in place; legacy rows stay NULL-owned and private."""
    db = tmp_path / "old.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("""CREATE TABLE detections (id INTEGER PRIMARY KEY AUTOINCREMENT, public_id VARCHAR(16) NOT NULL UNIQUE, run_id VARCHAR(40) NOT NULL UNIQUE,
            created_at DATETIME NOT NULL, source VARCHAR(16) NOT NULL, source_url TEXT, title VARCHAR(500), article_text TEXT NOT NULL, content_hash VARCHAR(64) NOT NULL,
            preview VARCHAR(300) NOT NULL, verdict VARCHAR(12) NOT NULL, confidence FLOAT NOT NULL, fake_probability FLOAT NOT NULL, real_probability FLOAT NOT NULL,
            risk_level VARCHAR(8) NOT NULL, word_count INTEGER NOT NULL, sentiment VARCHAR(12), sensationalism INTEGER, readability VARCHAR(12), topic VARCHAR(24),
            themes VARCHAR(300), score_type VARCHAR(12), model_version VARCHAR(64), red_flags TEXT, explanation TEXT, details TEXT)"""))
        c.execute(text("INSERT INTO detections (public_id,run_id,created_at,source,article_text,content_hash,preview,verdict,confidence,fake_probability,real_probability,"
                       "risk_level,word_count) VALUES ('old00001','run-old-1','2026-12-01 10:00:00','text','old article text','h','old article','FAKE',67,67,33,'HIGH',3)"))
    s = Storage(settings=dataclasses.replace(get_settings(), sqlite_path=db), force_sqlite=True)
    assert s.status.ok
    cols = {r[1] for r in create_engine(f"sqlite:///{db}").connect().execute(text("PRAGMA table_info(detections)"))}
    assert "user_id" in cols
    assert s.legacy_count() == 1 and s.legacy_list()[0]["public_id"] == "old00001"          # preserved
    from auth import authentication as A
    assert A.register(s, "New User", "new@test.example", "Str0ngPass!", "Str0ngPass!", True).ok
    uid = s.get_user_by_email("new@test.example")["id"]
    assert s.count_detections(user_id=uid) == 0 and s.get_detection("old00001", user_id=uid) is None   # NOT assigned to anyone
    assert Storage(settings=dataclasses.replace(get_settings(), sqlite_path=db), force_sqlite=True).legacy_count() == 1   # re-running migrations is idempotent
    assert {r[0] for r in create_engine(f"sqlite:///{db}").connect().execute(text("SELECT version FROM schema_migrations"))} == {1, 2}


@pytest.mark.skipif(not MYSQL_URL, reason="set TEST_MYSQL_URL to run against a real MySQL server")
def test_mysql_suite(make_user):
    st = Storage(url_override=MYSQL_URL)
    assert st.status.backend == "mysql", st.status
    from auth import authentication as A
    import uuid
    email = f"m{uuid.uuid4().hex[:6]}@test.example"
    assert A.register(st, "My SQL", email, "Str0ngPass!", "Str0ngPass!", True).ok
    uid = st.get_user_by_email(email)["id"]
    run_suite(st, lambda: (uid, email, ""))
