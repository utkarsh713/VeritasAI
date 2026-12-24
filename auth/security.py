"""Pure security helpers: validation, password hashing (bcrypt), tokens.  No Streamlit / DB imports."""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from typing import List, Tuple

import bcrypt

from config.settings import get_settings

EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
COMMON_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789", "1234567890", "qwerty123", "qwertyuiop", "iloveyou1",
    "admin123", "welcome1", "welcome123", "letmein123", "abc12345", "abcd1234", "passw0rd", "p@ssw0rd", "changeme1",
    "11111111", "00000000", "qazwsx123", "google123", "india123", "india@123", "test1234", "veritasai1",
}
MIN_PASSWORD, MAX_PASSWORD = 8, 128


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def validate_email(email: str) -> str | None:
    e = normalize_email(email)
    if not e:
        return "Please enter your email address."
    if len(e) > 254 or not EMAIL_RE.match(e) or ".." in e:
        return "Please enter a valid email address."
    return None


def validate_name(name: str) -> str | None:
    n = " ".join((name or "").split())
    if len(n) < 2:
        return "Please enter your full name (at least 2 characters)."
    if len(n) > 120:
        return "Name is too long (max 120 characters)."
    if re.search(r"[<>{}\[\]\\\x00-\x1f]", n):
        return "Name contains characters that are not allowed."
    return None


def check_password_policy(password: str, email: str = "", name: str = "") -> List[str]:
    """Return a list of unmet requirements (empty list = acceptable)."""
    errs: List[str] = []
    pw = password or ""
    if len(pw) < MIN_PASSWORD:
        errs.append(f"at least {MIN_PASSWORD} characters")
    if len(pw) > MAX_PASSWORD:
        errs.append(f"no more than {MAX_PASSWORD} characters")
    if not re.search(r"[A-Za-z]", pw):
        errs.append("at least one letter")
    if not re.search(r"\d", pw):
        errs.append("at least one number")
    if pw.strip() != pw or not pw.strip():
        errs.append("no leading/trailing spaces")
    if pw.lower() in COMMON_PASSWORDS:
        errs.append("not a commonly used password")
    local = normalize_email(email).split("@")[0]
    if len(local) >= 4 and local in pw.lower():
        errs.append("must not contain your email name")
    if len(set(pw)) < 4 and pw:
        errs.append("more variety of characters")
    return errs


def _prehash(password: str) -> bytes:
    """bcrypt only uses the first 72 bytes (and rejects NULs); pre-hashing removes both limits."""
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password or ""), (password_hash or "").encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return False


_DUMMY = None


def dummy_verify(password: str) -> None:
    """Burn the same CPU as a real check so response time doesn't reveal whether an e-mail exists."""
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = hash_password("dummy-password-for-timing")
    verify_password(password, _DUMMY)


def new_token() -> Tuple[str, str]:
    """Return ``(raw_token, sha256_hex)``.  Only the hash is ever stored."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()


def email_key(email: str) -> str:
    """Keyed hash of an e-mail for throttling tables (no plain e-mails of unknown users are stored)."""
    return hmac.new(get_settings().secret_key.encode(), normalize_email(email).encode(), hashlib.sha256).hexdigest()
