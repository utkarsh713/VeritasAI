"""Database operations for accounts, sessions, reset tokens, bookmarks and feedback (mixed into ``Storage``).

Every query that touches user-owned rows filters on ``user_id`` in SQL – authorization lives here, not in the UI.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import and_, delete, func, insert, select, update

from utils.schema import (FEEDBACK_TYPES, bookmarks, detections, feedback, login_attempts, password_reset_tokens, user_sessions,
                          users)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _user(row) -> Optional[Dict]:
    if row is None:
        return None
    d = dict(row._mapping)
    try:
        d["preferences"] = json.loads(d.get("preferences") or "{}")
    except ValueError:
        d["preferences"] = {}
    return d


class AccountsMixin:
    # ── users ─────────────────────────────────────────────────────────
    def create_user(self, full_name: str, email: str, password_hash: str) -> int:
        """Insert a user.  Raises ``sqlalchemy.exc.IntegrityError`` if the e-mail already exists."""
        now = utcnow()
        return self.run(lambda c: int(c.execute(insert(users).values(
            full_name=full_name, email=email, password_hash=password_hash, created_at=now, updated_at=now,
            is_active=True, is_admin=False, preferences="{}")).inserted_primary_key[0]))

    def get_user_by_email(self, email: str) -> Optional[Dict]:
        return self.run(lambda c: _user(c.execute(select(users).where(users.c.email == email)).first()))

    def get_user_by_id(self, user_id: int) -> Optional[Dict]:
        return self.run(lambda c: _user(c.execute(select(users).where(users.c.id == user_id)).first()))

    def update_profile(self, user_id: int, full_name: str, email: str) -> None:
        self.run(lambda c: c.execute(update(users).where(users.c.id == user_id).values(full_name=full_name, email=email, updated_at=utcnow())))

    def set_password_hash(self, user_id: int, password_hash: str) -> None:
        self.run(lambda c: c.execute(update(users).where(users.c.id == user_id).values(password_hash=password_hash, updated_at=utcnow())))

    def set_preferences(self, user_id: int, prefs: Dict) -> None:
        self.run(lambda c: c.execute(update(users).where(users.c.id == user_id).values(preferences=json.dumps(prefs), updated_at=utcnow())))

    def touch_login(self, user_id: int) -> None:
        self.run(lambda c: c.execute(update(users).where(users.c.id == user_id).values(last_login_at=utcnow())))

    def set_admin(self, email: str, value: bool) -> bool:
        return bool(self.run(lambda c: c.execute(update(users).where(users.c.email == email).values(is_admin=value)).rowcount))

    def count_users(self) -> int:
        return int(self.run(lambda c: c.execute(select(func.count()).select_from(users)).scalar() or 0))

    # ── server-side sessions ──────────────────────────────────────────
    def create_session(self, user_id: int, token_hash: str, expires_at: datetime, remember: bool) -> None:
        self.run(lambda c: c.execute(insert(user_sessions).values(user_id=user_id, token_hash=token_hash, created_at=utcnow(),
                                                                   expires_at=expires_at, remember=remember)))

    def get_session_user(self, token_hash: str) -> Optional[Dict]:
        """Return the active user for a valid, unexpired session token hash (else ``None``)."""
        def _do(c):
            r = c.execute(select(users, user_sessions.c.expires_at.label("session_expires"), user_sessions.c.remember)
                          .join(user_sessions, user_sessions.c.user_id == users.c.id)
                          .where(and_(user_sessions.c.token_hash == token_hash, user_sessions.c.expires_at > utcnow(),
                                      users.c.is_active.is_(True)))).first()
            return _user(r)
        return self.run(_do)

    def revoke_session(self, token_hash: str) -> None:
        self.run(lambda c: c.execute(delete(user_sessions).where(user_sessions.c.token_hash == token_hash)))

    def revoke_all_sessions(self, user_id: int) -> None:
        self.run(lambda c: c.execute(delete(user_sessions).where(user_sessions.c.user_id == user_id)))

    def purge_expired(self) -> None:
        def _do(c):
            c.execute(delete(user_sessions).where(user_sessions.c.expires_at < utcnow()))
            c.execute(delete(password_reset_tokens).where(password_reset_tokens.c.expires_at < utcnow() - timedelta(days=1)))
            c.execute(delete(login_attempts).where(login_attempts.c.created_at < utcnow() - timedelta(days=2)))
        self.run(_do)

    # ── throttling ────────────────────────────────────────────────────
    def record_attempt(self, kind: str, key_hash: str, success: bool) -> None:
        self.run(lambda c: c.execute(insert(login_attempts).values(kind=kind, key_hash=key_hash, success=success, created_at=utcnow())))

    def recent_failures(self, kind: str, key_hash: str, window_minutes: int) -> int:
        since = utcnow() - timedelta(minutes=window_minutes)
        return int(self.run(lambda c: c.execute(select(func.count()).select_from(login_attempts).where(and_(
            login_attempts.c.kind == kind, login_attempts.c.key_hash == key_hash, login_attempts.c.success.is_(False),
            login_attempts.c.created_at >= since))).scalar() or 0))

    def clear_attempts(self, kind: str, key_hash: str) -> None:
        self.run(lambda c: c.execute(delete(login_attempts).where(and_(login_attempts.c.kind == kind, login_attempts.c.key_hash == key_hash))))

    # ── password reset tokens ─────────────────────────────────────────
    def create_reset_token(self, user_id: int, token_hash: str, expires_at: datetime) -> None:
        def _do(c):
            c.execute(update(password_reset_tokens).where(and_(password_reset_tokens.c.user_id == user_id, password_reset_tokens.c.used_at.is_(None)))
                      .values(used_at=utcnow()))                      # invalidate older outstanding tokens
            c.execute(insert(password_reset_tokens).values(user_id=user_id, token_hash=token_hash, created_at=utcnow(), expires_at=expires_at))
        self.run(_do)

    def peek_reset_token(self, token_hash: str) -> Optional[int]:
        """user_id if the token is valid & unused (does not consume it)."""
        return self.run(lambda c: c.execute(select(password_reset_tokens.c.user_id).where(and_(
            password_reset_tokens.c.token_hash == token_hash, password_reset_tokens.c.used_at.is_(None),
            password_reset_tokens.c.expires_at > utcnow()))).scalar())

    def consume_reset_token(self, token_hash: str) -> Optional[int]:
        """Atomically mark a valid token as used and return its user_id.  A second call returns ``None`` (single use)."""
        def _do(c):
            uid = c.execute(select(password_reset_tokens.c.user_id).where(and_(
                password_reset_tokens.c.token_hash == token_hash, password_reset_tokens.c.used_at.is_(None),
                password_reset_tokens.c.expires_at > utcnow()))).scalar()
            if uid is None:
                return None
            n = c.execute(update(password_reset_tokens).where(and_(password_reset_tokens.c.token_hash == token_hash,
                                                                   password_reset_tokens.c.used_at.is_(None)))
                          .values(used_at=utcnow())).rowcount
            return uid if n == 1 else None                           # lost the race → someone else consumed it
        return self.run(_do)

    # ── bookmarks (a user can bookmark only their own detections) ─────
    def _owned_detection_id(self, c, public_id: str, user_id: int) -> Optional[int]:
        return c.execute(select(detections.c.id).where(and_(detections.c.public_id == public_id, detections.c.user_id == user_id))).scalar()

    def add_bookmark(self, public_id: str, *, user_id: int) -> bool:
        self._need_user(user_id)

        def _do(c):
            did = self._owned_detection_id(c, public_id, user_id)
            if did is None:
                return False
            if c.execute(select(bookmarks.c.id).where(and_(bookmarks.c.user_id == user_id, bookmarks.c.detection_id == did))).first():
                return True
            c.execute(insert(bookmarks).values(user_id=user_id, detection_id=did, created_at=utcnow()))
            return True
        return self._guard(_do, False)

    def remove_bookmark(self, public_id: str, *, user_id: int) -> bool:
        self._need_user(user_id)

        def _do(c):
            did = self._owned_detection_id(c, public_id, user_id)
            if did is None:
                return False
            return bool(c.execute(delete(bookmarks).where(and_(bookmarks.c.user_id == user_id, bookmarks.c.detection_id == did))).rowcount)
        return self._guard(_do, False)

    def bookmarked_ids(self, public_ids: List[str], *, user_id: int) -> set:
        self._need_user(user_id)
        if not public_ids:
            return set()

        def _do(c):
            q = select(detections.c.public_id).join(bookmarks, bookmarks.c.detection_id == detections.c.id).where(and_(
                bookmarks.c.user_id == user_id, detections.c.user_id == user_id, detections.c.public_id.in_(public_ids)))
            return {r[0] for r in c.execute(q)}
        return self._guard(_do, set())

    def _bm_query(self, user_id: int, search: Optional[str]):
        from utils.storage import _like_escape
        cols = [c for c in detections.c if c.name != "article_text"]
        q = select(*cols, bookmarks.c.created_at.label("bookmarked_at")).join(bookmarks, bookmarks.c.detection_id == detections.c.id).where(
            and_(bookmarks.c.user_id == user_id, detections.c.user_id == user_id))
        if search and search.strip():
            like = f"%{_like_escape(search.strip())}%"
            q = q.where(detections.c.preview.like(like, escape="\\") | detections.c.title.like(like, escape="\\"))
        return q

    def list_bookmarks(self, *, user_id: int, search: Optional[str] = None, limit: int = 20, offset: int = 0) -> List[Dict]:
        self._need_user(user_id)
        return self._guard(lambda c: [self._row(r) | {"bookmarked_at": r._mapping["bookmarked_at"]} for r in c.execute(
            self._bm_query(user_id, search).order_by(bookmarks.c.created_at.desc()).limit(limit).offset(offset))], [])

    def count_bookmarks(self, *, user_id: int, search: Optional[str] = None) -> int:
        self._need_user(user_id)
        return self._guard(lambda c: int(c.execute(select(func.count()).select_from(self._bm_query(user_id, search).subquery())).scalar() or 0), 0)

    # ── feedback ──────────────────────────────────────────────────────
    def add_feedback(self, public_id: str, feedback_type: str, comment: Optional[str], *, user_id: int) -> bool:
        self._need_user(user_id)
        if feedback_type not in FEEDBACK_TYPES:
            raise ValueError("invalid feedback type")
        comment = (comment or "").strip()[:1000] or None

        def _do(c):
            did = self._owned_detection_id(c, public_id, user_id)
            if did is None:
                return False
            c.execute(insert(feedback).values(user_id=user_id, detection_id=did, feedback_type=feedback_type, comment=comment, created_at=utcnow()))
            return True
        return self._guard(_do, False)

    def list_feedback(self, public_id: str, *, user_id: int) -> List[Dict]:
        self._need_user(user_id)

        def _do(c):
            did = self._owned_detection_id(c, public_id, user_id)
            if did is None:
                return []
            q = select(feedback).where(and_(feedback.c.detection_id == did, feedback.c.user_id == user_id)).order_by(feedback.c.created_at.desc())
            return [dict(r._mapping) for r in c.execute(q)]
        return self._guard(_do, [])

    def admin_list_feedback(self, limit: int = 100) -> List[Dict]:
        """ALL users' feedback – callers MUST verify ``is_admin`` first (see ``auth.authentication.require_admin``)."""
        def _do(c):
            q = (select(feedback.c.id, feedback.c.feedback_type, feedback.c.comment, feedback.c.created_at, users.c.email, detections.c.public_id,
                        detections.c.verdict, detections.c.preview)
                 .join(users, users.c.id == feedback.c.user_id).join(detections, detections.c.id == feedback.c.detection_id)
                 .order_by(feedback.c.created_at.desc()).limit(limit))
            return [dict(r._mapping) for r in c.execute(q)]
        return self._guard(_do, [])
