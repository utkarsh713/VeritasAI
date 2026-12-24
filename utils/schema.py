"""SQLAlchemy table definitions (single source of truth for the database schema)."""
from __future__ import annotations

from sqlalchemy import (BigInteger, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, MetaData, String, Table,
                        Text, UniqueConstraint)
from sqlalchemy.dialects import mysql

metadata = MetaData()
ID = BigInteger().with_variant(Integer, "sqlite")          # SQLite needs INTEGER PRIMARY KEY for autoincrement
_MYSQL = dict(mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci", mysql_engine="InnoDB")

# ── users & authentication ───────────────────────────────────────────────
users = Table(
    "users", metadata,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("full_name", String(120), nullable=False),
    Column("email", String(254), nullable=False, unique=True),          # stored lower-case
    Column("password_hash", String(120), nullable=False),               # bcrypt ($2b$…) – never plain text
    Column("created_at", DateTime, nullable=False),
    Column("updated_at", DateTime, nullable=False),
    Column("is_active", Boolean, nullable=False, default=True),
    Column("is_admin", Boolean, nullable=False, default=False),         # only settable from the server shell (scripts/make_admin.py)
    Column("preferences", Text),                                         # JSON: language, theme, news region, alerts, voice language
    Column("last_login_at", DateTime),
    **_MYSQL)

user_sessions = Table(                                                   # server-side sessions (cookie holds only a random token; we store its hash)
    "user_sessions", metadata,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("user_id", ID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("token_hash", String(64), nullable=False, unique=True),
    Column("created_at", DateTime, nullable=False),
    Column("expires_at", DateTime, nullable=False, index=True),
    Column("remember", Boolean, nullable=False, default=False),
    **_MYSQL)

login_attempts = Table(                                                  # throttling for login / reset requests (keyed by hash of email → no enumeration)
    "login_attempts", metadata,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("kind", String(12), nullable=False),                          # login | reset
    Column("key_hash", String(64), nullable=False),
    Column("success", Boolean, nullable=False, default=False),
    Column("created_at", DateTime, nullable=False),
    Index("ix_attempts_lookup", "kind", "key_hash", "created_at"),
    **_MYSQL)

password_reset_tokens = Table(
    "password_reset_tokens", metadata,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("user_id", ID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("token_hash", String(64), nullable=False, unique=True),       # only the hash is stored
    Column("created_at", DateTime, nullable=False),
    Column("expires_at", DateTime, nullable=False),
    Column("used_at", DateTime),
    **_MYSQL)

# ── detections (existing table; user_id added by migration 2) ────────────
detections = Table(
    "detections", metadata,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("public_id", String(16), nullable=False, unique=True),
    Column("run_id", String(40), nullable=False, unique=True),           # idempotency key (Streamlit reruns)
    Column("user_id", ID, nullable=True, index=True),                     # NULL = legacy record from before accounts existed
    Column("created_at", DateTime, nullable=False, index=True),
    Column("source", String(16), nullable=False, default="text"),        # text | voice | url | news | image
    Column("source_url", Text),
    Column("title", String(500)),
    Column("article_text", Text().with_variant(mysql.MEDIUMTEXT(), "mysql"), nullable=False),
    Column("content_hash", String(64), nullable=False, index=True),
    Column("preview", String(300), nullable=False),
    Column("verdict", String(12), nullable=False, index=True),
    Column("confidence", Float, nullable=False),
    Column("fake_probability", Float, nullable=False),
    Column("real_probability", Float, nullable=False),
    Column("risk_level", String(8), nullable=False, index=True),
    Column("word_count", Integer, nullable=False, default=0),
    Column("sentiment", String(12)),
    Column("sensationalism", Integer),
    Column("readability", String(12)),
    Column("topic", String(24), index=True),
    Column("themes", String(300)),
    Column("score_type", String(12)),
    Column("model_version", String(64)),
    Column("red_flags", Text),
    Column("explanation", Text),
    Column("details", Text),
    **_MYSQL)
Index("ix_detections_created_verdict", detections.c.created_at, detections.c.verdict)

# ── user-owned data ───────────────────────────────────────────────────────
bookmarks = Table(
    "bookmarks", metadata,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("user_id", ID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("detection_id", ID, ForeignKey("detections.id", ondelete="CASCADE"), nullable=False),
    Column("created_at", DateTime, nullable=False),
    UniqueConstraint("user_id", "detection_id", name="uq_bookmark_user_detection"),
    **_MYSQL)

feedback = Table(
    "feedback", metadata,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("user_id", ID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("detection_id", ID, ForeignKey("detections.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("feedback_type", String(12), nullable=False),                 # correct | incorrect | report
    Column("comment", Text),
    Column("created_at", DateTime, nullable=False),
    **_MYSQL)

schema_migrations = Table(
    "schema_migrations", metadata,
    Column("version", Integer, primary_key=True, autoincrement=False),
    Column("description", String(200), nullable=False),
    Column("applied_at", DateTime, nullable=False),
    **_MYSQL)

FEEDBACK_TYPES = ("correct", "incorrect", "report")
