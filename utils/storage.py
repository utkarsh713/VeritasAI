"""Persistent storage for detection history and analytics.

Primary backend: **MySQL** (via SQLAlchemy + PyMySQL).
Graceful degradation: if MySQL cannot be reached and ``DB_FALLBACK_SQLITE`` is
true (default) a local SQLite file is used and the UI shows a visible warning,
so the application never crashes because the database is down.  If neither can
be opened, all methods return safe empty values and ``status.ok`` is ``False``.

All statistics are computed from stored rows – nothing is simulated.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, create_engine, delete, func, insert, or_, select, text
from sqlalchemy.engine import URL, Engine
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

from config.settings import Settings, get_settings
from core.topics import find_themes
from utils.accounts_store import AccountsMixin
from utils.migrations import run_migrations
from utils.schema import bookmarks, detections, feedback

log = logging.getLogger(__name__)

@dataclass
class DBStatus:
    backend: str = "none"          # mysql | sqlite | none
    ok: bool = False
    target: str = ""               # human-readable target (no password)
    message: str = ""
    mysql_error: Optional[str] = None
    fallback: bool = False

    @property
    def label(self) -> str:
        return {"mysql": "MySQL", "sqlite": "SQLite (fallback)", "none": "Unavailable"}[self.backend]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _friendly_mysql_error(exc: Exception) -> str:
    raw = str(getattr(exc, "orig", exc))
    code = None
    args = getattr(getattr(exc, "orig", None), "args", None)
    if args and isinstance(args[0], int):
        code = args[0]
    hints = {
        2003: "MySQL server is not reachable (is it running, and are DB_HOST / DB_PORT correct?)",
        2002: "MySQL server is not reachable (is it running?)",
        1045: "Access denied – check DB_USER / DB_PASSWORD in .env",
        1049: "Database does not exist and could not be created",
        1044: "User has no permission on this database",
        2006: "MySQL server has gone away",
    }
    return f"{hints.get(code, 'MySQL connection failed')} [{raw[:160]}]"


class StorageUnavailable(RuntimeError):
    """Raised by ``Storage.run`` when the database cannot be used (auth code must not silently continue)."""


class Storage(AccountsMixin):
    """Thread-safe facade over the database.

    **Authorization rule:** every method that returns or changes user data takes a *required* keyword ``user_id`` and
    filters on it in SQL.  Records with ``user_id IS NULL`` (legacy) are reachable only through ``legacy_*`` methods.
    """

    def __init__(self, settings: Optional[Settings] = None, *, force_sqlite: bool = False,
                 url_override: Optional[str] = None):
        self.s = settings or get_settings()
        self.force_sqlite = force_sqlite
        self.url_override = url_override
        self.engine: Optional[Engine] = None
        self.status = DBStatus()
        self.last_error: Optional[str] = None
        self._lock = threading.RLock()
        self.connect()

    # ------------------------------------------------------------------
    # connection management
    # ------------------------------------------------------------------
    def _mysql_url(self, with_db: bool = True) -> URL:
        return URL.create("mysql+pymysql", username=self.s.db_user, password=self.s.db_password,
                          host=self.s.db_host, port=self.s.db_port,
                          database=self.s.db_name if with_db else None, query={"charset": "utf8mb4"})

    def _try_mysql(self) -> Engine:
        url: Any = self.url_override or self.s.db_url or self._mysql_url()
        args = {"connect_timeout": self.s.db_connect_timeout}

        def make(u) -> Engine:
            return create_engine(u, pool_pre_ping=True, pool_recycle=1800, pool_size=5,
                                 max_overflow=5, connect_args=args, future=True)

        eng = make(url)
        try:
            with eng.connect() as c:
                c.execute(text("SELECT 1"))
            return eng
        except OperationalError as exc:
            code = getattr(getattr(exc, "orig", None), "args", [None])[0]
            if code == 1049 and not (self.url_override or self.s.db_url):
                # Database missing: try to create it (needs CREATE privilege).
                eng.dispose()
                admin = make(self._mysql_url(with_db=False))
                with admin.begin() as c:
                    c.execute(text(f"CREATE DATABASE IF NOT EXISTS `{self.s.db_name}` "
                                   "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
                admin.dispose()
                eng = make(url)
                with eng.connect() as c:
                    c.execute(text("SELECT 1"))
                return eng
            raise

    def _try_sqlite(self) -> Engine:
        self.s.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        eng = create_engine(f"sqlite:///{self.s.sqlite_path}", future=True,
                            connect_args={"check_same_thread": False, "timeout": 10})
        with eng.connect() as c:
            c.execute(text("SELECT 1"))
        return eng

    def connect(self) -> DBStatus:
        """(Re)connect, create tables, and record a human-readable status."""
        with self._lock:
            if self.engine is not None:
                self.engine.dispose()
                self.engine = None
            mysql_err: Optional[str] = None
            if not self.force_sqlite:
                try:
                    self.engine = self._try_mysql()
                    run_migrations(self.engine)
                    self.status = DBStatus("mysql", True, f"{self.s.db_user}@{self.s.db_host}:{self.s.db_port}/{self.s.db_name}",
                                           "Connected to MySQL", None, False)
                    log.info("Connected to MySQL at %s", self.status.target)
                    return self.status
                except Exception as exc:
                    mysql_err = _friendly_mysql_error(exc)
                    log.warning("MySQL unavailable: %s", mysql_err)
                    self.engine = None
            if self.force_sqlite or self.s.db_fallback_sqlite:
                try:
                    self.engine = self._try_sqlite()
                    run_migrations(self.engine)
                    msg = "Using local SQLite fallback" if mysql_err else "Using SQLite"
                    self.status = DBStatus("sqlite", True, str(self.s.sqlite_path), msg, mysql_err, bool(mysql_err))
                    return self.status
                except Exception as exc:
                    log.error("SQLite fallback failed: %s", exc)
                    mysql_err = f"{mysql_err or ''} | SQLite: {exc}"
            self.status = DBStatus("none", False, "", "No database available – history will not be saved.", mysql_err, False)
            return self.status

    @property
    def ok(self) -> bool:
        return self.status.ok and self.engine is not None

    def _guard(self, fn, default):
        """Run ``fn(connection)``; on DB error degrade gracefully."""
        if not self.ok:
            return default
        try:
            with self._lock, self.engine.begin() as conn:
                self.last_error = None
                return fn(conn)
        except OperationalError as exc:
            self.last_error = _friendly_mysql_error(exc)
            log.error("Database operation failed (connection): %s", self.last_error)
            self.status.message = f"Database error: {self.last_error}"
        except SQLAlchemyError as exc:
            self.last_error = str(exc)[:300]
            log.error("Database operation failed: %s", exc)
        return default

    def run(self, fn):
        """Like ``_guard`` but raises :class:`StorageUnavailable` – used by authentication code, where silently
        returning a default (e.g. "user not found") would be wrong."""
        if not self.ok:
            raise StorageUnavailable("The database is not available.")
        try:
            with self._lock, self.engine.begin() as conn:
                return fn(conn)
        except OperationalError as exc:
            self.last_error = _friendly_mysql_error(exc)
            log.error("Database operation failed (connection): %s", self.last_error)
            raise StorageUnavailable(self.last_error) from exc
        except IntegrityError:
            raise
        except SQLAlchemyError as exc:
            log.error("Database operation failed: %s", exc)
            raise StorageUnavailable("Database error") from exc


    # ------------------------------------------------------------------
    # detections (always scoped by user_id)
    # ------------------------------------------------------------------
    def content_hash(self, text_: str) -> str:
        return hmac.new(self.s.secret_key.encode(), text_.strip().encode("utf-8"), hashlib.sha256).hexdigest()

    @staticmethod
    def _need_user(user_id) -> int:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
            raise ValueError("a valid user_id is required")
        return user_id

    def save_detection(self, text_: str, result: Dict, *, user_id: int, source: str = "text", run_id: Optional[str] = None,
                       source_url: Optional[str] = None, title: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """Insert a detection for ``user_id``.  Idempotent per ``run_id`` (rerun-safe).  Returns ``(saved, public_id)``."""
        self._need_user(user_id)
        run_id = run_id or uuid.uuid4().hex
        public_id = uuid.uuid4().hex[:8]
        preview = " ".join(text_.split())
        preview = preview[:297] + "..." if len(preview) > 300 else preview
        themes = find_themes(text_)
        row = dict(
            public_id=public_id, run_id=run_id, user_id=user_id, created_at=_utcnow(), source=source, source_url=source_url,
            title=(title or None) and title[:500], article_text=text_, content_hash=self.content_hash(text_),
            preview=preview, verdict=result["verdict"], confidence=float(result["confidence"]),
            fake_probability=float(result["fake_probability"]), real_probability=float(result["real_probability"]),
            risk_level=result["risk_level"], word_count=int(result.get("word_count", 0)),
            sentiment=result.get("sentiment"), sensationalism=int(result.get("sensationalism_score", 0)),
            readability=result.get("readability"), topic=result.get("topic"),
            themes="," + ",".join(themes) + "," if themes else "",
            score_type=result.get("score_type"), model_version=result.get("model_version"),
            red_flags=json.dumps(result.get("red_flags", []), ensure_ascii=False),
            explanation=json.dumps(result.get("explanation", []), ensure_ascii=False),
            details=json.dumps({k: result.get(k) for k in (
                "signals", "recommendations", "heuristic_score", "ml_probability_fake", "reliability",
                "verdict_label", "flesch_score", "sentence_count", "has_citations", "language", "language_warning")}, ensure_ascii=False),
        )

        def _do(conn):
            try:
                conn.execute(insert(detections).values(**row))
                return True, public_id
            except IntegrityError:          # same run_id already stored → rerun, not a new analysis
                existing = conn.execute(select(detections.c.public_id).where(
                    and_(detections.c.run_id == run_id, detections.c.user_id == user_id))).scalar()
                return False, existing
        return self._guard(_do, (False, None))

    def delete_detection(self, public_id: str, *, user_id: int) -> bool:
        """Delete ONE of the user's detections (and its bookmarks / feedback)."""
        self._need_user(user_id)

        def _do(conn):
            did = conn.execute(select(detections.c.id).where(and_(detections.c.public_id == public_id, detections.c.user_id == user_id))).scalar()
            if did is None:
                return False
            conn.execute(delete(bookmarks).where(bookmarks.c.detection_id == did))
            conn.execute(delete(feedback).where(feedback.c.detection_id == did))
            conn.execute(delete(detections).where(and_(detections.c.id == did, detections.c.user_id == user_id)))
            return True
        return self._guard(_do, False)

    def clear_user_history(self, *, user_id: int) -> int:
        """Delete all of THIS user's detections (never anyone else's, never legacy rows)."""
        self._need_user(user_id)

        def _do(conn):
            ids = [r[0] for r in conn.execute(select(detections.c.id).where(detections.c.user_id == user_id))]
            for k in range(0, len(ids), 500):
                chunk = ids[k:k + 500]
                conn.execute(delete(bookmarks).where(bookmarks.c.detection_id.in_(chunk)))
                conn.execute(delete(feedback).where(feedback.c.detection_id.in_(chunk)))
            return conn.execute(delete(detections).where(detections.c.user_id == user_id)).rowcount or 0
        return self._guard(_do, 0)

    # ------------------------------------------------------------------
    # reads
    # ------------------------------------------------------------------
    @staticmethod
    def _row(r, full: bool = False) -> Dict:
        d = dict(r._mapping)
        d["created_at_iso"] = d["created_at"].strftime("%Y-%m-%dT%H:%M:%SZ")
        for k in ("red_flags", "explanation", "details"):
            if k in d:
                try:
                    d[k] = json.loads(d[k]) if d[k] else ([] if k != "details" else {})
                except (TypeError, ValueError):
                    d[k] = [] if k != "details" else {}
        if not full:
            d.pop("article_text", None)
        return d

    def _filter(self, q, *, user_id: Optional[int], search: Optional[str] = None, verdict: Optional[str] = None,
                date_from=None, date_to=None):
        if user_id is None:
            q = q.where(detections.c.user_id.is_(None))              # legacy-only (admin) queries
        else:
            q = q.where(detections.c.user_id == user_id)
        if verdict and verdict != "ALL":
            q = q.where(detections.c.verdict == verdict)
        if date_from:
            q = q.where(detections.c.created_at >= datetime.combine(date_from, datetime.min.time()))
        if date_to:
            q = q.where(detections.c.created_at < datetime.combine(date_to + timedelta(days=1), datetime.min.time()))
        if search and search.strip():
            like = f"%{_like_escape(search.strip())}%"
            q = q.where(or_(detections.c.preview.like(like, escape="\\"),
                            detections.c.article_text.like(like, escape="\\"),
                            detections.c.public_id == search.strip().lstrip("#"),
                            detections.c.title.like(like, escape="\\")))
        return q

    def list_detections(self, *, user_id: int, search: Optional[str] = None, verdict: Optional[str] = None,
                        limit: int = 25, offset: int = 0, date_from=None, date_to=None, newest_first: bool = True) -> List[Dict]:
        self._need_user(user_id)
        return self._list(user_id, search, verdict, limit, offset, date_from, date_to, newest_first)

    def _list(self, user_id, search, verdict, limit, offset, date_from, date_to, newest_first) -> List[Dict]:
        def _do(conn):
            cols = [c for c in detections.c if c.name != "article_text"]
            q = self._filter(select(*cols), user_id=user_id, search=search, verdict=verdict, date_from=date_from, date_to=date_to)
            order = (detections.c.created_at.desc(), detections.c.id.desc()) if newest_first else (detections.c.created_at.asc(), detections.c.id.asc())
            return [self._row(r) for r in conn.execute(q.order_by(*order).limit(limit).offset(offset))]
        return self._guard(_do, [])

    def count_detections(self, *, user_id: int, search: Optional[str] = None, verdict: Optional[str] = None,
                         date_from=None, date_to=None) -> int:
        self._need_user(user_id)
        return self._count(user_id, search, verdict, date_from, date_to)

    def _count(self, user_id, search=None, verdict=None, date_from=None, date_to=None) -> int:
        def _do(conn):
            q = self._filter(select(func.count()).select_from(detections), user_id=user_id, search=search, verdict=verdict,
                             date_from=date_from, date_to=date_to)
            return int(conn.execute(q).scalar() or 0)
        return self._guard(_do, 0)

    def get_detection(self, public_id: str, *, user_id: int) -> Optional[Dict]:
        self._need_user(user_id)

        def _do(conn):
            r = conn.execute(select(detections).where(and_(detections.c.public_id == public_id, detections.c.user_id == user_id))).first()
            return self._row(r, full=True) if r else None
        return self._guard(_do, None)

    def recent(self, n: int = 8, *, user_id: int) -> List[Dict]:
        return self.list_detections(user_id=user_id, limit=n)

    def summary(self, *, user_id: int) -> Dict[str, Any]:
        self._need_user(user_id)
        empty = {"total": 0, "fake": 0, "suspicious": 0, "real": 0, "avg_fake_probability": None}

        def _do(conn):
            rows = conn.execute(select(detections.c.verdict, func.count()).where(detections.c.user_id == user_id)
                                .group_by(detections.c.verdict)).all()
            c = {v: int(n) for v, n in rows}
            avg = conn.execute(select(func.avg(detections.c.fake_probability)).where(detections.c.user_id == user_id)).scalar()
            return {"total": sum(c.values()), "fake": c.get("FAKE", 0), "suspicious": c.get("SUSPICIOUS", 0), "real": c.get("REAL", 0),
                    "avg_fake_probability": round(float(avg), 1) if avg is not None else None}
        return self._guard(_do, empty)

    def _series(self, user_id: int, buckets: Dict, keyfn) -> List[Dict]:
        start = min(buckets)

        def _do(conn):
            q = select(detections.c.created_at, detections.c.verdict).where(and_(detections.c.user_id == user_id, detections.c.created_at >= datetime.combine(start, datetime.min.time())))
            for created, verdict in conn.execute(q):
                k = keyfn(created.date())
                if k in buckets:
                    buckets[k][verdict] = buckets[k].get(verdict, 0) + 1
            return True
        self._guard(_do, False)
        return buckets

    def daily_counts(self, days: int = 7, *, user_id: int) -> List[Dict]:
        """Per-day counts for the last ``days`` days (zero-filled, UTC)."""
        self._need_user(user_id)
        today = _utcnow().date()
        b = {(today - timedelta(days=i)): {"FAKE": 0, "SUSPICIOUS": 0, "REAL": 0} for i in range(days - 1, -1, -1)}
        b = self._series(user_id, b, lambda d: d)
        return [{"date": d.isoformat(), "label": d.strftime("%a"), "fake": v["FAKE"], "suspicious": v["SUSPICIOUS"], "real": v["REAL"],
                 "total": sum(v.values())} for d, v in b.items()]

    def weekly_counts(self, weeks: int = 8, *, user_id: int) -> List[Dict]:
        self._need_user(user_id)
        today = _utcnow().date()
        monday = today - timedelta(days=today.weekday())
        b = {monday - timedelta(weeks=i): {"FAKE": 0, "SUSPICIOUS": 0, "REAL": 0} for i in range(weeks - 1, -1, -1)}
        b = self._series(user_id, b, lambda d: d - timedelta(days=d.weekday()))
        return [{"date": d.isoformat(), "label": d.strftime("%d %b"), "fake": v["FAKE"], "suspicious": v["SUSPICIOUS"], "real": v["REAL"],
                 "total": sum(v.values())} for d, v in b.items()]

    def monthly_counts(self, months: int = 6, *, user_id: int) -> List[Dict]:
        self._need_user(user_id)
        t = _utcnow().date().replace(day=1)
        keys = []
        y, m = t.year, t.month
        for _ in range(months):
            keys.append(t.replace(year=y, month=m))
            m -= 1
            if m == 0:
                y, m = y - 1, 12
        b = {k: {"FAKE": 0, "SUSPICIOUS": 0, "REAL": 0} for k in sorted(keys)}
        b = self._series(user_id, b, lambda d: d.replace(day=1))
        return [{"date": d.isoformat(), "label": d.strftime("%b %Y"), "fake": v["FAKE"], "suspicious": v["SUSPICIOUS"], "real": v["REAL"],
                 "total": sum(v.values())} for d, v in b.items()]

    def _group(self, column, user_id: int, order_desc: bool = True) -> Dict[str, int]:
        def _do(conn):
            q = select(column, func.count()).where(detections.c.user_id == user_id).group_by(column)
            return {(k or "Other"): int(n) for k, n in conn.execute(q.order_by(func.count().desc()))}
        return self._guard(_do, {})

    def category_counts(self, *, user_id: int) -> Dict[str, int]:
        self._need_user(user_id)
        return self._group(detections.c.topic, user_id)

    def sentiment_counts(self, *, user_id: int) -> Dict[str, int]:
        self._need_user(user_id)
        got = self._group(detections.c.sentiment, user_id)
        return {k: got.get(k, 0) for k in ("Positive", "Neutral", "Negative")}

    def theme_counts(self, limit: int = 8, *, user_id: int) -> List[Dict]:
        """All-time keyword themes across the user's detections (most analyzed topics)."""
        self._need_user(user_id)

        def _do(conn):
            counts: Dict[str, int] = {}
            for (themes,) in conn.execute(select(detections.c.themes).where(detections.c.user_id == user_id)):
                for t_ in filter(None, (themes or "").split(",")):
                    counts[t_] = counts.get(t_, 0) + 1
            return [{"topic": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:limit]]
        return self._guard(_do, [])

    def category_verdict_counts(self, *, user_id: int) -> Dict[str, Dict[str, int]]:
        self._need_user(user_id)

        def _do(conn):
            out: Dict[str, Dict[str, int]] = {}
            q = select(detections.c.topic, detections.c.verdict, func.count()).where(detections.c.user_id == user_id).group_by(detections.c.topic, detections.c.verdict)
            for topic, verdict, n in conn.execute(q):
                out.setdefault(topic or "Other", {"FAKE": 0, "SUSPICIOUS": 0, "REAL": 0})[verdict] = int(n)
            return out
        return self._guard(_do, {})

    def risk_counts(self, *, user_id: int) -> Dict[str, int]:
        self._need_user(user_id)
        got = self._group(detections.c.risk_level, user_id)
        return {k: got.get(k, 0) for k in ("LOW", "MEDIUM", "HIGH")}

    def trending(self, days: int = 7, limit: int = 6, *, user_id: int) -> List[Dict]:
        """The user's most frequent keyword themes in the last ``days`` days vs. the prior period."""
        self._need_user(user_id)
        now = _utcnow()
        cur_start, prev_start = now - timedelta(days=days), now - timedelta(days=2 * days)

        def _do(conn):
            q = select(detections.c.created_at, detections.c.themes).where(and_(detections.c.user_id == user_id, detections.c.created_at >= prev_start))
            cur: Dict[str, int] = {}
            prev: Dict[str, int] = {}
            for created, themes in conn.execute(q):
                bucket = cur if created >= cur_start else prev
                for t in filter(None, (themes or "").split(",")):
                    bucket[t] = bucket.get(t, 0) + 1
            return [{"topic": n, "count": c, "trend": "up" if c > prev.get(n, 0) else "down" if c < prev.get(n, 0) else "stable"}
                    for n, c in sorted(cur.items(), key=lambda kv: -kv[1])[:limit]]
        return self._guard(_do, [])

    def export_rows(self, *, user_id: int, limit: int = 5000, **filters) -> List[Dict]:
        return self.list_detections(user_id=user_id, limit=limit, **filters)

    # ------------------------------------------------------------------
    # legacy (pre-accounts) records – administrator use only; callers MUST verify is_admin first
    # ------------------------------------------------------------------
    def legacy_count(self) -> int:
        return self._count(None)

    def legacy_list(self, limit: int = 50, offset: int = 0) -> List[Dict]:
        return self._list(None, None, None, limit, offset, None, None, True)
