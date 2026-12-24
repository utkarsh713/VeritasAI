import smtplib
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from auth import authentication as A, security as sec
from config.settings import get_settings
from tests.helpers import unique_email
from utils.schema import password_reset_tokens, user_sessions

PW = "Str0ngPass!"


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ── passwords ─────────────────────────────────────────────────────────────
def test_bcrypt_hash_roundtrip_and_no_plaintext():
    h = sec.hash_password(PW)
    assert h.startswith("$2") and PW not in h and sec.verify_password(PW, h) and not sec.verify_password(PW + "x", h)
    assert sec.hash_password(PW) != h                                           # salted
    long_pw = "a1" * 100
    assert sec.verify_password(long_pw, sec.hash_password(long_pw)) and not sec.verify_password(long_pw[:-1], sec.hash_password(long_pw))   # >72 bytes handled
    assert not sec.verify_password("x", "not-a-hash") and not sec.verify_password("", h)


@pytest.mark.parametrize("pw,ok", [("Str0ngPass!", True), ("short1", False), ("allletters", False), ("12345678", False), ("password123", False),
                                   ("  spaced1pw ", False), ("a" * 129 + "1", False), ("aaaaaaa1", False), ("Valid-pass-42", True)])
def test_password_policy(pw, ok):
    assert (sec.check_password_policy(pw, "x@y.com", "N") == []) == ok


def test_password_must_not_contain_email_name():
    assert sec.check_password_policy("ashwini2024X", "ashwini@x.com")


@pytest.mark.parametrize("email,ok", [("a@b.co", True), ("first.last+tag@sub.example.com", True), ("bad", False), ("a@b", False), ("a..b@c.com", False), ("", False), ("a b@c.com", False), ("x" * 250 + "@a.com", False)])
def test_email_validation(email, ok):
    assert (sec.validate_email(email) is None) == ok


# ── registration ──────────────────────────────────────────────────────────
def test_register_validations_and_duplicate(store):
    r = A.register(store, "A", "bad", "short", "x", False)
    assert set(r.errors) >= {"full_name", "email", "password", "confirm", "terms"}
    em = unique_email()
    assert A.register(store, "Asha Rao", em.upper(), PW, PW, True).ok
    dup = A.register(store, "Other", em, PW, PW, True)
    assert not dup.ok and "already exists" in dup.errors["email"]
    row = store.get_user_by_email(em)
    assert row["email"] == em and row["password_hash"].startswith("$2") and PW not in row["password_hash"] and row["is_active"] and not row["is_admin"]


def test_name_xss_chars_rejected(store):
    assert "full_name" in A.register(store, "<script>alert(1)</script>", unique_email(), PW, PW, True).errors


# ── login ─────────────────────────────────────────────────────────────────
def test_login_success_and_failures_are_indistinguishable(store, make_user):
    uid, em, pw = make_user()
    ok = A.login(store, em.upper(), pw)
    assert ok.ok and ok.user.id == uid and len(ok.token) > 30
    bad_pw = A.login(store, em, "WrongPass1!")
    ghost = A.login(store, unique_email("ghost"), "WrongPass1!")
    assert not bad_pw.ok and not ghost.ok and bad_pw.errors == ghost.errors == {"_": A.GENERIC_LOGIN_ERROR}   # no account enumeration
    assert not A.login(store, "", "").ok


def test_session_token_stored_hashed_and_restorable(store, make_user):
    uid, em, pw = make_user()
    res = A.login(store, em, pw)
    from sqlalchemy import text
    hashes = [r[0] for r in store.engine.connect().execute(text("SELECT token_hash FROM user_sessions"))]
    assert res.token not in hashes and sec.hash_token(res.token) in hashes                                  # only hash stored
    assert A.restore_session(store, res.token).id == uid
    assert A.restore_session(store, "garbage") is None and A.restore_session(store, None) is None and A.restore_session(store, 12345) is None


def test_logout_revokes_session(store, make_user):
    _, em, pw = make_user()
    tok = A.login(store, em, pw).token
    A.logout(store, tok)
    assert A.restore_session(store, tok) is None


def test_session_expiry_and_remember_me(store, make_user):
    uid, em, pw = make_user()
    short = A.login(store, em, pw, remember=False).token
    long = A.login(store, em, pw, remember=True).token
    with store.engine.connect() as c:
        rows = {r[0]: r[1] for r in c.execute(user_sessions.select().with_only_columns(user_sessions.c.token_hash, user_sessions.c.expires_at))}
    s_exp, l_exp = rows[sec.hash_token(short)], rows[sec.hash_token(long)]
    assert timedelta(hours=11) < s_exp - now() < timedelta(hours=13) and timedelta(days=29) < l_exp - now() < timedelta(days=31)
    with store.engine.begin() as c:
        c.execute(update(user_sessions).where(user_sessions.c.token_hash == sec.hash_token(short)).values(expires_at=now() - timedelta(minutes=1)))
    assert A.restore_session(store, short) is None and A.restore_session(store, long) is not None


def test_deactivated_user_cannot_login_or_restore(store, make_user):
    from utils.schema import users
    uid, em, pw = make_user()
    tok = A.login(store, em, pw).token
    with store.engine.begin() as c:
        c.execute(update(users).where(users.c.id == uid).values(is_active=False))
    assert A.restore_session(store, tok) is None and not A.login(store, em, pw).ok


def test_lockout_after_repeated_failures_even_with_correct_password(store, make_user):
    _, em, pw = make_user()
    for _ in range(get_settings().max_login_failures):
        assert not A.login(store, em, "nope-nope-1").ok
    r = A.login(store, em, pw)
    assert not r.ok and "Too many" in r.errors["_"]
    ghost = unique_email("g")
    for _ in range(5):
        A.login(store, ghost, "nope")
    assert "Too many" in A.login(store, ghost, "x").errors["_"]                  # unknown e-mails are throttled identically


# ── password reset ────────────────────────────────────────────────────────
def test_reset_flow_single_use_expiry_and_session_revocation(store, make_user, tmp_path, monkeypatch):
    uid, em, pw = make_user()
    sess = A.login(store, em, pw).token
    raw, th = sec.new_token()
    store.create_reset_token(uid, th, now() + timedelta(minutes=30))
    assert A.check_reset_token(store, raw) and not A.check_reset_token(store, "bad")
    weak = A.reset_password(store, raw, "short", "short")
    assert not weak.ok and "password" in weak.errors and A.check_reset_token(store, raw)       # failed attempt does not burn the token
    assert not A.reset_password(store, raw, "NewStr0ng#1", "Mismatch#1").ok
    done = A.reset_password(store, raw, "NewStr0ng#1", "NewStr0ng#1")
    assert done.ok
    assert not A.reset_password(store, raw, "Another#Pass1", "Another#Pass1").ok                # single use
    assert A.login(store, em, "NewStr0ng#1").ok and not A.login(store, em, pw).ok
    assert A.restore_session(store, sess) is None                                               # old sessions revoked
    from sqlalchemy import text
    assert raw not in [r[0] for r in store.engine.connect().execute(text("SELECT token_hash FROM password_reset_tokens"))]   # hash only


def test_expired_and_superseded_reset_tokens(store, make_user):
    uid, em, pw = make_user()
    raw1, h1 = sec.new_token()
    store.create_reset_token(uid, h1, now() - timedelta(minutes=1))
    assert not A.check_reset_token(store, raw1)
    raw2, h2 = sec.new_token(); raw3, h3 = sec.new_token()
    store.create_reset_token(uid, h2, now() + timedelta(minutes=30))
    store.create_reset_token(uid, h3, now() + timedelta(minutes=30))                            # newer request invalidates older
    assert not A.check_reset_token(store, raw2) and A.check_reset_token(store, raw3)


def test_reset_request_same_response_for_known_and_unknown_email(store, make_user, monkeypatch, tmp_path):
    monkeypatch.setattr(A, "BASE_DIR", tmp_path)
    _, em, _ = make_user()
    known, unknown = A.request_password_reset(store, em), A.request_password_reset(store, unique_email("nobody"))
    assert known.ok and unknown.ok and known.info == unknown.info == "generic"
    log = (tmp_path / "data" / "dev_reset_links.log").read_text()
    assert em in log and "reset_token=" in log                                                   # dev mode: link goes to the server log only
    assert "nobody" not in log


def test_reset_rate_limited(store, make_user, monkeypatch, tmp_path):
    monkeypatch.setattr(A, "BASE_DIR", tmp_path)
    _, em, _ = make_user()
    for _ in range(A.RESET_REQUESTS_PER_HOUR + 2):
        A.request_password_reset(store, em)
    assert (tmp_path / "data" / "dev_reset_links.log").read_text().count(em) == A.RESET_REQUESTS_PER_HOUR


def test_reset_unavailable_in_production_without_smtp(store, make_user):
    import dataclasses
    s = dataclasses.replace(get_settings(), app_env="production")
    r = A.request_password_reset(store, unique_email(), s)
    assert not r.ok and "not configured" in r.errors["_"]


def test_reset_sends_email_when_smtp_configured(store, make_user, monkeypatch):
    import dataclasses
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None): sent["host"] = host
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def ehlo(self): pass
        def starttls(self, context=None): sent["tls"] = True
        def login(self, u, p): sent["login"] = u
        def send_message(self, msg): sent["to"], sent["body"] = msg["To"], msg.get_content()
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    s = dataclasses.replace(get_settings(), smtp_host="smtp.test", smtp_from="no-reply@test", smtp_user="u", smtp_password="p", app_env="production")
    _, em, _ = make_user()
    assert A.request_password_reset(store, em, s).ok
    assert sent["to"] == em and sent["tls"] and "reset_token=" in sent["body"] and "30 minutes" in sent["body"] and "p" != sent.get("password")


# ── profile / password change ─────────────────────────────────────────────
def test_change_password_and_profile_uniqueness(store, make_user):
    uid, em, pw = make_user()
    uid2, em2, _ = make_user()
    assert not A.change_password(store, uid, "wrong", "NewStr0ng#1", "NewStr0ng#1").ok
    assert A.change_password(store, uid, pw, "NewStr0ng#1", "NewStr0ng#1").ok and A.login(store, em, "NewStr0ng#1").ok
    assert "already used" in A.update_profile(store, uid, "Name", em2).errors["email"]
    r = A.update_profile(store, uid, "  New   Name ", em)
    assert r.ok and r.user.full_name == "New Name"


def test_preferences_roundtrip_and_whitelist(store, make_user):
    uid, em, pw = make_user()
    A.save_preferences(store, uid, {"language": "hi", "theme": "light", "evil": "x"})
    prefs = A.login(store, em, pw).user.preferences
    assert prefs["language"] == "hi" and prefs["theme"] == "light" and "evil" not in prefs and prefs["news_region"] == "in"
