"""End-to-end UI tests using Streamlit's AppTest (runs the real app script headlessly)."""
import time
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from auth import authentication as A
from config.constants import EXAMPLES
from tests.helpers import unique_email
from utils.ui import get_storage

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PW = "Str0ngPass!"
PAGES = ["dashboard", "detect", "news", "url", "image", "factcheck", "history", "analytics", "bookmarks", "vera", "settings", "help"]


def new_app() -> AppTest:
    return AppTest.from_file(APP, default_timeout=60)


def make_account(name="Test User"):
    stg = get_storage()
    email = unique_email()
    assert A.register(stg, name, email, PW, PW, True).ok
    return email


def logged_in(email=None, page="dashboard", **extra) -> AppTest:
    email = email or make_account()
    res = A.login(get_storage(), email, PW)
    at = new_app()
    at.session_state["auth_user"], at.session_state["auth_token"] = res.user, res.token
    at.session_state["auth_verified_at"], at.session_state["cookie_checked"], at.session_state["page"] = time.time(), True, page
    for k, v in extra.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


def btn(at, key):
    return next(b for b in at.button if b.key == key)


def analyze(at, text=EXAMPLES[0]):
    at.text_area(key="w_detect_text").set_value(text).run()
    btn(at, "btn_analyze").click().run()
    assert not at.exception, at.exception


# ── public / auth flow ────────────────────────────────────────────────────
def test_landing_page_is_public_and_navigates():
    at = new_app(); at.run()
    assert not at.exception and [b.key for b in at.button][:2] == ["nav_login", "nav_register"]
    assert any("Verify. Analyze. Trust." in m.value for m in at.markdown) and not at.sidebar.button
    btn(at, "nav_login").click().run()
    assert at.session_state.auth_view == "login" and at.text_input(key="login_email")


def test_register_then_login_through_the_forms():
    at = new_app(); at.run(); btn(at, "nav_register").click().run()
    em = unique_email()
    at.text_input(key="reg_name").set_value("Asha Rao"); at.text_input(key="reg_email").set_value(em)
    at.text_input(key="reg_pw").set_value(PW); at.text_input(key="reg_cf").set_value(PW); at.checkbox(key="reg_terms").check()
    [b for b in at.button if b.label == "Create account"][0].click().run()
    assert at.session_state.auth_view == "login" and any("Account created" in m.value for m in at.markdown)
    row = get_storage().get_user_by_email(em)
    assert row["password_hash"].startswith("$2") and PW not in row["password_hash"]
    at.text_input(key="login_email").set_value(em); at.text_input(key="login_password").set_value(PW)
    [b for b in at.button if b.label == "Login"][0].click().run()
    assert not at.exception and at.session_state["auth_user"].email == em and at.session_state.page == "dashboard"
    assert any("Welcome back, Asha" in m.value for m in at.markdown) and at.sidebar.button


def test_register_validation_and_duplicate_errors_shown():
    em = make_account()
    at = new_app(); at.run(); btn(at, "nav_register").click().run()
    at.text_input(key="reg_name").set_value("X"); at.text_input(key="reg_email").set_value(em)
    at.text_input(key="reg_pw").set_value("weak"); at.text_input(key="reg_cf").set_value("different")
    [b for b in at.button if b.label == "Create account"][0].click().run()
    html = " ".join(m.value for m in at.markdown)
    assert "Passwords do not match" in html and "Terms and Conditions" in html and "at least 8" in html and "at least 2 characters" in html
    assert "auth_user" not in at.session_state
    at.text_input(key="reg_name").set_value("Valid Name"); at.text_input(key="reg_pw").set_value(PW); at.text_input(key="reg_cf").set_value(PW); at.checkbox(key="reg_terms").check()
    [b for b in at.button if b.label == "Create account"][0].click().run()
    assert "already exists" in " ".join(m.value for m in at.markdown) and at.session_state.auth_view == "register"


def test_invalid_login_generic_message_and_no_session():
    em = make_account()
    at = new_app(); at.run(); btn(at, "nav_login").click().run()
    for email, pw in ((em, "WrongPass1!"), (unique_email("ghost"), "WrongPass1!")):
        at.text_input(key="login_email").set_value(email); at.text_input(key="login_password").set_value(pw)
        [b for b in at.button if b.label == "Login"][0].click().run()
        assert any("Invalid email or password." in m.value for m in at.markdown) and "auth_user" not in at.session_state


@pytest.mark.parametrize("page", PAGES + ["admin"])
def test_protected_pages_require_authentication(page):
    at = new_app(); at.session_state["page"] = page; at.session_state["cookie_checked"] = True; at.run()
    assert not at.exception and "auth_user" not in at.session_state
    assert not at.sidebar.button and not [b for b in at.button if (b.key or "").startswith(("nav_hist", "btn_analyze"))]
    assert not at.text_area


def test_forgot_password_generic_message_and_reset_page_rejects_bad_token():
    at = new_app(); at.session_state["auth_view"] = "forgot"; at.run()
    at.text_input(key="forgot_email").set_value(unique_email("nobody")); [b for b in at.button if b.label == "Send reset link"][0].click().run()
    assert any("If an account exists" in m.value for m in at.markdown) and not at.exception
    at2 = new_app(); at2.query_params["reset_token"] = "not-a-real-token"; at2.run()
    assert any("invalid or has expired" in m.value for m in at2.markdown) and not at2.exception


def test_logout_clears_session_and_revokes_token():
    em = make_account(); at = logged_in(em)
    token = at.session_state["auth_token"]
    btn(at, "nav_logout").click().run()
    assert "auth_user" not in at.session_state and at.session_state.auth_view == "login" and not at.sidebar.button
    assert A.restore_session(get_storage(), token) is None
    assert at.session_state.get("last_result") is None


# ── authenticated pages ───────────────────────────────────────────────────
def test_every_page_renders_for_logged_in_user():
    at = logged_in()
    for p in PAGES:
        btn(at, f"nav_{p}").click().run()
        assert not at.exception, (p, at.exception)
        assert at.session_state.page == p


def test_new_account_dashboard_shows_empty_state_not_fake_numbers():
    at = logged_in()
    html = " ".join(m.value for m in at.markdown)
    assert "No analyses yet" in html and "stat-number\">0<" in html.replace("stat-number green", "stat-number").replace("stat-number red", "stat-number").replace("stat-number yellow", "stat-number")


def test_detect_saves_for_current_user_once_and_keeps_text():
    em = make_account(); at = logged_in(em, "detect")
    analyze(at)
    r = at.session_state.last_result
    uid = at.session_state["auth_user"].id
    assert r["verdict"] == "FAKE" and r["score_type"] == "heuristic" and at.text_area(key="w_detect_text").value == EXAMPLES[0]
    stg = get_storage()
    assert stg.count_detections(user_id=uid) == 1 and stg.get_detection(r["public_id"], user_id=uid)["verdict"] == "FAKE"
    at.run(); at.run()
    assert stg.count_detections(user_id=uid) == 1                                              # reruns never duplicate
    assert any("HEURISTIC RISK SCORE – NOT A TRAINED MODEL" in m.value for m in at.markdown)  # mandated label
    analyze(at, EXAMPLES[1])
    assert at.session_state.last_result["verdict"] == "REAL" and stg.count_detections(user_id=uid) == 2


def test_validation_messages_and_example_clear():
    at = logged_in(page="detect")
    btn(at, "btn_analyze").click().run()
    assert at.session_state.detect_error and at.session_state.last_result is None
    at.text_area(key="w_detect_text").set_value("too short").run(); btn(at, "btn_analyze").click().run()
    assert "at least 20" in at.session_state.detect_error
    btn(at, "btn_example").click().run(); assert at.text_area(key="w_detect_text").value in EXAMPLES
    btn(at, "btn_clear").click().run(); assert at.text_area(key="w_detect_text").value == ""


def test_users_cannot_see_each_others_history_in_the_ui():
    a_email, b_email = make_account("Alice"), make_account("Bob")
    a = logged_in(a_email, "detect"); analyze(a)
    pid = a.session_state.last_result["public_id"]
    b = logged_in(b_email, "history")
    html = " ".join(m.value for m in b.markdown)
    assert pid not in html and "No detections yet" in html
    b.session_state["hist_search"] = pid; b.run()
    assert pid not in " ".join(m.value for m in b.markdown)
    a_hist = logged_in(a_email, "history")
    assert pid in " ".join(m.value for m in a_hist.markdown)


def test_bookmark_feedback_pdf_actions():
    at = logged_in(page="detect"); analyze(at)
    pid, uid = at.session_state.last_result["public_id"], at.session_state["auth_user"].id
    stg = get_storage()
    btn(at, "det_bm").click().run()
    assert stg.count_bookmarks(user_id=uid) == 1
    at.radio(key="det_fb_type").set_value("incorrect"); at.text_input(key="det_fb_comment").set_value("looks fine to me")
    btn(at, "det_fb_send").click().run()
    assert stg.list_feedback(pid, user_id=uid)[0]["feedback_type"] == "incorrect"
    assert any(d for d in at.get("download_button"))                                           # PDF download offered
    btn(at, "nav_bookmarks").click().run()
    assert pid in " ".join(m.value for m in at.markdown) and not at.exception
    btn(at, f"bm_open_{pid}").click().run(); assert not at.exception
    btn(at, f"bm_rm_{pid}").click().run(); assert stg.count_bookmarks(user_id=uid) == 0


def test_history_delete_one_and_clear_all_with_confirmation():
    at = logged_in(page="detect"); analyze(at); analyze(at, EXAMPLES[1])
    uid, stg = at.session_state["auth_user"].id, get_storage()
    btn(at, "nav_history").click().run()
    at.selectbox(key="hist_selected_box").select_index(1).run()
    sel = at.selectbox(key="hist_selected_box").value
    btn(at, f"hist_del_{sel}").click().run(); btn(at, "hist_del_yes").click().run()
    assert stg.count_detections(user_id=uid) == 1
    btn(at, "hist_clear").click().run(); assert at.session_state.hist_confirm_clear
    btn(at, "hist_clear_no").click().run(); assert stg.count_detections(user_id=uid) == 1
    btn(at, "hist_clear").click().run(); btn(at, "hist_clear_yes").click().run()
    assert stg.count_detections(user_id=uid) == 0 and not at.exception


def test_history_filters_and_sort():
    at = logged_in(page="detect"); analyze(at); analyze(at, EXAMPLES[1])
    btn(at, "nav_history").click().run()
    at.selectbox(key="hist_verdict").set_value("REAL").run()
    html = " ".join(m.value for m in at.markdown)
    assert "label-pill real" in html and "label-pill fake" not in html
    at.selectbox(key="hist_sort").set_value("oldest").run(); assert not at.exception
    at.selectbox(key="hist_verdict").set_value("ALL").run(); at.text_input(key="hist_search").set_value("zzzz-none").run()
    assert "No detections match" in " ".join(m.value for m in at.markdown)


def test_topbar_search_goes_to_history():
    at = logged_in(page="dashboard")
    at.text_input(key="topbar_search").set_value("miracle").run()
    assert at.session_state.page == "history" and at.session_state.hist_search == "miracle"


def test_url_page_blocks_internal_addresses():
    at = logged_in(page="url")
    at.text_input(key="url_input").set_value("http://169.254.169.254/latest/meta-data/")
    [b for b in at.button if "Analyze" in b.label][0].click().run()
    assert at.session_state.url_error[0] == "blocked"


def test_factcheck_hub_without_key_says_unavailable_and_never_invents():
    at = logged_in(page="factcheck")
    at.text_input(key="fc_input").set_value("5G causes illness"); [b for b in at.button if "Search" in b.label][0].click().run()
    html = " ".join(m.value for m in at.markdown)
    assert not at.exception and "unavailable" in html and "GOOGLE_FACTCHECK_API_KEY" in html and "Search trusted fact-checkers" in html
    assert "Rating:" not in html


def test_image_page_without_upload_and_ocr_status():
    at = logged_in(page="image")
    assert not at.exception and at.text_area(key="w_ocr_text")
    at.text_area(key="w_ocr_text").set_value("SHOCKING miracle cure EXPOSED!!! share before DELETED, they don't want you to know").run()
    btn(at, "img_analyze").click().run()
    assert at.session_state.img_result["source"] == "image" and at.session_state.img_result["verdict"] in ("FAKE", "SUSPICIOUS")


def test_vera_page_chat_and_clear():
    at = logged_in(page="vera")
    at.chat_input[0].set_value("What are trusted sources?").run()
    msgs = at.session_state.chat_messages
    assert msgs[-1]["role"] == "assistant" and "Alt News" in msgs[-1]["content"] and msgs[-1]["mode"] == "fallback"
    assert any("OFFLINE MODE" in m.value for m in at.markdown)
    btn(at, "vera_clear").click().run(); assert len(at.session_state.chat_messages) == 1


def test_floating_chat_widget():
    at = logged_in(page="detect")
    btn(at, "chat_toggle").click().run()
    at.text_input(key="chat_input").set_value("hello"); [b for b in at.button if b.label == "➤"][0].click(); at.run()
    assert at.session_state.chat_messages[-1]["role"] == "assistant"


def test_settings_language_theme_and_persistence():
    em = make_account(); at = logged_in(em, "settings")
    at.selectbox[0].set_value("hi")                       # first selectbox in preferences form = language
    at.radio[0].set_value("light")
    [b for b in at.button if b.label == "Save changes"][-1].click().run()
    assert at.session_state.lang == "hi" and at.session_state.theme == "light" and not at.exception
    assert "डैशबोर्ड" in " ".join(b.label for b in at.sidebar.button)
    prefs = A.login(get_storage(), em, PW).user.preferences                                  # persisted in the DB
    assert prefs["language"] == "hi" and prefs["theme"] == "light"


def test_settings_profile_update_changes_only_own_account():
    a_email, b_email = make_account("Alice"), make_account("Bob")
    at = logged_in(a_email, "settings")
    at.text_input(key="prof_name").set_value("Alice Renamed"); [b for b in at.button if b.label == "Save changes"][0].click().run()
    assert get_storage().get_user_by_email(a_email)["full_name"] == "Alice Renamed" and get_storage().get_user_by_email(b_email)["full_name"] == "Bob"


def test_admin_page_requires_db_verified_admin():
    em = make_account(); at = logged_in(em, "admin")
    assert at.session_state.page == "admin" and not at.exception
    assert not [b for b in at.button if b.key == "nav_admin"]                                    # not offered…
    assert not any("Registered users" in str(m.label) for m in at.metric)                        # …and the page does not render for non-admins
    stg = get_storage(); stg.set_admin(em, True)
    at2 = logged_in(em, "admin")
    assert any("Registered users" in m.label for m in at2.metric)
    stg.set_admin(em, False)
    # a stale session that still *claims* admin is not trusted: the DB is re-checked
    at2.session_state["auth_user"].is_admin = True; at2.run()
    assert not any("Registered users" in m.label for m in at2.metric)


def test_db_fallback_banner_shown_when_mysql_is_down():
    at = logged_in()
    assert any("MySQL is unavailable" in m.value for m in at.markdown)
