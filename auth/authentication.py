"""Authentication service: register, login, sessions, password reset, profile.

Framework-free (no Streamlit) so it is fully unit-testable.  Streamlit glue lives in ``auth/session.py``.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy.exc import IntegrityError

from auth import mailer, security as sec
from config.settings import BASE_DIR, Settings, get_settings
from utils.storage import Storage, StorageUnavailable

log = logging.getLogger(__name__)
RESET_MINUTES = 30
RESET_REQUESTS_PER_HOUR = 3
GENERIC_LOGIN_ERROR = "Invalid email or password."
DEFAULT_PREFS = {"language": "en", "theme": "light", "news_region": "in", "notifications": True, "voice_lang": "en-IN"}


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@dataclass
class AuthUser:
    id: int
    full_name: str
    email: str
    is_admin: bool = False
    created_at: Optional[datetime] = None
    preferences: Dict = field(default_factory=dict)

    @classmethod
    def from_row(cls, row: Dict) -> "AuthUser":
        prefs = {**DEFAULT_PREFS, **(row.get("preferences") or {})}
        return cls(id=int(row["id"]), full_name=row["full_name"], email=row["email"], is_admin=bool(row.get("is_admin")),
                   created_at=row.get("created_at"), preferences=prefs)


@dataclass
class Result:
    ok: bool
    errors: Dict[str, str] = field(default_factory=dict)       # field -> message ("_" = general)
    user: Optional[AuthUser] = None
    token: Optional[str] = None
    remember: bool = False
    info: str = ""


# ── registration ─────────────────────────────────────────────────────────
def register(st: Storage, full_name: str, email: str, password: str, confirm: str, accepted_terms: bool) -> Result:
    errs: Dict[str, str] = {}
    name = " ".join((full_name or "").split())
    email_n = sec.normalize_email(email)
    if (e := sec.validate_name(name)):
        errs["full_name"] = e
    if (e := sec.validate_email(email_n)):
        errs["email"] = e
    problems = sec.check_password_policy(password, email_n, name)
    if problems:
        errs["password"] = "Password needs: " + ", ".join(problems) + "."
    if password != confirm:
        errs["confirm"] = "Passwords do not match."
    if not accepted_terms:
        errs["terms"] = "Please accept the Terms and Conditions to continue."
    if errs:
        return Result(False, errs)
    try:
        if st.get_user_by_email(email_n):
            return Result(False, {"email": "An account with this email already exists. Try logging in."})
        uid = st.create_user(name, email_n, sec.hash_password(password))
    except IntegrityError:                                     # lost a race with a concurrent registration
        return Result(False, {"email": "An account with this email already exists. Try logging in."})
    except StorageUnavailable:
        return Result(False, {"_": "The database is currently unavailable. Please try again later."})
    log.info("User registered (id=%s)", uid)                   # no e-mail / password in logs
    return Result(True)


# ── login / sessions ─────────────────────────────────────────────────────
def login(st: Storage, email: str, password: str, remember: bool = False, s: Optional[Settings] = None) -> Result:
    s = s or get_settings()
    email_n = sec.normalize_email(email)
    if not email_n or not password:
        return Result(False, {"_": GENERIC_LOGIN_ERROR})
    key = sec.email_key(email_n)
    try:
        if st.recent_failures("login", key, s.lockout_minutes) >= s.max_login_failures:
            sec.dummy_verify(password)
            return Result(False, {"_": f"Too many failed attempts. Please wait {s.lockout_minutes} minutes and try again."})
        row = st.get_user_by_email(email_n)
        valid = False
        if row is None:
            sec.dummy_verify(password)                         # constant-ish time, identical message
        else:
            valid = sec.verify_password(password, row["password_hash"]) and bool(row["is_active"])
        if not valid:
            st.record_attempt("login", key, False)
            return Result(False, {"_": GENERIC_LOGIN_ERROR})
        st.clear_attempts("login", key)
        raw, th = sec.new_token()
        expires = _now() + (timedelta(days=s.remember_days) if remember else timedelta(hours=s.session_hours))
        st.create_session(row["id"], th, expires, remember)
        st.touch_login(row["id"])
        try:
            st.purge_expired()
        except StorageUnavailable:
            pass
        return Result(True, user=AuthUser.from_row(row), token=raw, remember=remember)
    except StorageUnavailable:
        return Result(False, {"_": "The database is currently unavailable. Please try again later."})


def restore_session(st: Storage, raw_token: Optional[str]) -> Optional[AuthUser]:
    if not isinstance(raw_token, str) or not raw_token or len(raw_token) > 200:
        return None
    try:
        row = st.get_session_user(sec.hash_token(raw_token))
    except StorageUnavailable:
        return None
    return AuthUser.from_row(row) if row else None


def logout(st: Storage, raw_token: Optional[str]) -> None:
    if raw_token:
        try:
            st.revoke_session(sec.hash_token(raw_token))
        except StorageUnavailable:
            pass


# ── password reset ───────────────────────────────────────────────────────
def _dev_log_link(link: str, email: str) -> None:
    """DEVELOPMENT ONLY: write the link to the server console + a local file (never shown in the web UI)."""
    log.warning("DEVELOPMENT PASSWORD RESET LINK for %s: %s", email, link)
    try:
        path = Path(BASE_DIR / "data" / "dev_reset_links.log")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(f"{_now().isoformat()}Z {email} {link}\n")
    except OSError:
        pass


def request_password_reset(st: Storage, email: str, s: Optional[Settings] = None) -> Result:
    """Always returns the same outward result for known and unknown e-mails (no account enumeration)."""
    s = s or get_settings()
    email_n = sec.normalize_email(email)
    if sec.validate_email(email_n):
        return Result(False, {"email": "Please enter a valid email address."})
    if not s.smtp_configured and not s.is_development:
        return Result(False, {"_": "Password reset by email is not configured on this server. Please contact the administrator."})
    key = sec.email_key(email_n)
    try:
        if st.recent_failures("reset", key, 60) >= RESET_REQUESTS_PER_HOUR:
            return Result(True, info="generic")                # silently ignore floods, same message
        st.record_attempt("reset", key, False)
        row = st.get_user_by_email(email_n)
        if row and row["is_active"]:
            raw, th = sec.new_token()
            st.create_reset_token(row["id"], th, _now() + timedelta(minutes=RESET_MINUTES))
            link = f"{s.base_url}/?reset_token={raw}"
            if s.smtp_configured:
                mailer.send_reset_email(s, row["email"], row["full_name"], link, RESET_MINUTES)
            else:
                _dev_log_link(link, row["email"])
    except StorageUnavailable:
        return Result(False, {"_": "The database is currently unavailable. Please try again later."})
    return Result(True, info="generic")


def check_reset_token(st: Storage, raw_token: str) -> bool:
    try:
        return st.peek_reset_token(sec.hash_token(raw_token)) is not None
    except StorageUnavailable:
        return False


def reset_password(st: Storage, raw_token: str, new_password: str, confirm: str) -> Result:
    th = sec.hash_token(raw_token)
    try:
        uid = st.peek_reset_token(th)
        if uid is None:
            return Result(False, {"_": "This reset link is invalid or has expired. Please request a new one."})
        user = st.get_user_by_id(uid)
        problems = sec.check_password_policy(new_password, user["email"], user["full_name"])
        errs: Dict[str, str] = {}
        if problems:
            errs["password"] = "Password needs: " + ", ".join(problems) + "."
        if new_password != confirm:
            errs["confirm"] = "Passwords do not match."
        if errs:
            return Result(False, errs)
        uid2 = st.consume_reset_token(th)                       # atomic, single use
        if uid2 is None:
            return Result(False, {"_": "This reset link is invalid or has expired. Please request a new one."})
        st.set_password_hash(uid2, sec.hash_password(new_password))
        st.revoke_all_sessions(uid2)                            # sign out everywhere
        st.clear_attempts("login", sec.email_key(user["email"]))
        return Result(True)
    except StorageUnavailable:
        return Result(False, {"_": "The database is currently unavailable. Please try again later."})


# ── account management (always acts on the authenticated user's own id) ──
def change_password(st: Storage, user_id: int, current: str, new: str, confirm: str) -> Result:
    row = st.get_user_by_id(user_id)
    if not row or not sec.verify_password(current, row["password_hash"]):
        return Result(False, {"current": "Current password is incorrect."})
    problems = sec.check_password_policy(new, row["email"], row["full_name"])
    if problems:
        return Result(False, {"password": "Password needs: " + ", ".join(problems) + "."})
    if new != confirm:
        return Result(False, {"confirm": "Passwords do not match."})
    st.set_password_hash(user_id, sec.hash_password(new))
    return Result(True)


def update_profile(st: Storage, user_id: int, full_name: str, email: str) -> Result:
    name = " ".join((full_name or "").split())
    email_n = sec.normalize_email(email)
    errs: Dict[str, str] = {}
    if (e := sec.validate_name(name)):
        errs["full_name"] = e
    if (e := sec.validate_email(email_n)):
        errs["email"] = e
    if errs:
        return Result(False, errs)
    other = st.get_user_by_email(email_n)
    if other and other["id"] != user_id:
        return Result(False, {"email": "That email is already used by another account."})
    try:
        st.update_profile(user_id, name, email_n)
    except IntegrityError:
        return Result(False, {"email": "That email is already used by another account."})
    return Result(True, user=AuthUser.from_row(st.get_user_by_id(user_id)))


def save_preferences(st: Storage, user_id: int, prefs: Dict) -> None:
    clean = {k: prefs[k] for k in DEFAULT_PREFS if k in prefs}
    st.set_preferences(user_id, clean)
