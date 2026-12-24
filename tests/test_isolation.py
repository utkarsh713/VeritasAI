"""User A must never be able to read or change user B's data – verified at the database layer."""
import pytest

from core.detector import FakeNewsDetector
from utils.storage import Storage

det = FakeNewsDetector()
TEXT = "SHOCKING miracle cure EXPOSED!!! Big Pharma BANNED this, share before it gets DELETED!!! Whistleblower reveals the truth."


@pytest.fixture
def two_users(store, make_user):
    a, b = make_user("Alice")[0], make_user("Bob")[0]
    ok, pid_a = store.save_detection(TEXT, det.analyze(TEXT), user_id=a, run_id=f"iso-a-{a}")
    ok, pid_b = store.save_detection(TEXT + " Bob's own text.", det.analyze(TEXT), user_id=b, run_id=f"iso-b-{b}")
    return store, a, b, pid_a, pid_b


def test_history_queries_are_per_user(two_users):
    st, a, b, pa, pb = two_users
    assert [r["public_id"] for r in st.list_detections(user_id=a)] == [pa]
    assert [r["public_id"] for r in st.list_detections(user_id=b)] == [pb]
    assert st.count_detections(user_id=a) == 1 == st.count_detections(user_id=b)
    assert st.count_detections(user_id=a, search=pb) == 0                      # can't find B's record by id/search either
    assert st.get_detection(pb, user_id=a) is None and st.get_detection(pa, user_id=b) is None
    assert [r["public_id"] for r in st.export_rows(user_id=a)] == [pa]


def test_aggregates_are_per_user(two_users, make_user):
    st, a, b, pa, pb = two_users
    c = make_user("Carol")[0]
    for fn in (st.summary, st.category_counts, st.risk_counts, st.sentiment_counts, st.theme_counts, st.category_verdict_counts, st.recent):
        assert not fn(user_id=c) or fn(user_id=c) in ({"total": 0, "fake": 0, "suspicious": 0, "real": 0, "avg_fake_probability": None},) \
            or (isinstance(fn(user_id=c), dict) and sum(v if isinstance(v, int) else 0 for v in fn(user_id=c).values()) == 0), fn.__name__
    assert st.summary(user_id=c)["total"] == 0 and st.daily_counts(7, user_id=c)[-1]["total"] == 0 and st.trending(user_id=c) == []


def test_cannot_delete_or_clear_other_users_data(two_users):
    st, a, b, pa, pb = two_users
    assert st.delete_detection(pb, user_id=a) is False and st.count_detections(user_id=b) == 1
    assert st.clear_user_history(user_id=a) == 1 and st.count_detections(user_id=b) == 1       # clearing A never touches B


def test_bookmarks_are_per_user_and_owner_only(two_users):
    st, a, b, pa, pb = two_users
    assert st.add_bookmark(pb, user_id=a) is False                              # A cannot bookmark B's detection
    assert st.add_bookmark(pa, user_id=a) and st.add_bookmark(pa, user_id=a)   # idempotent
    assert st.count_bookmarks(user_id=a) == 1 and st.count_bookmarks(user_id=b) == 0
    assert st.bookmarked_ids([pa, pb], user_id=a) == {pa} and st.bookmarked_ids([pa], user_id=b) == set()
    assert st.remove_bookmark(pa, user_id=b) is False and st.count_bookmarks(user_id=a) == 1
    assert [r["public_id"] for r in st.list_bookmarks(user_id=a)] == [pa] and st.list_bookmarks(user_id=b) == []
    assert st.remove_bookmark(pa, user_id=a) and st.count_bookmarks(user_id=a) == 0


def test_feedback_is_per_user_and_owner_only(two_users):
    st, a, b, pa, pb = two_users
    assert st.add_feedback(pb, "incorrect", "x", user_id=a) is False
    assert st.add_feedback(pa, "incorrect", "looks wrong", user_id=a) and st.list_feedback(pa, user_id=b) == []
    assert len(st.list_feedback(pa, user_id=a)) == 1
    with pytest.raises(ValueError):
        st.add_feedback(pa, "hacked", None, user_id=a)
    assert any(f["public_id"] == pa for f in st.admin_list_feedback())             # only the admin-labelled method sees all feedback


def test_deleting_a_detection_removes_its_bookmarks_and_feedback(two_users):
    st, a, b, pa, pb = two_users
    st.add_bookmark(pa, user_id=a); st.add_feedback(pa, "correct", None, user_id=a)
    assert st.delete_detection(pa, user_id=a)
    assert st.count_bookmarks(user_id=a) == 0 and not [f for f in st.admin_list_feedback() if f["public_id"] == pa]


def test_legacy_rows_invisible_to_users(store, make_user):
    from sqlalchemy import update
    from utils.schema import detections
    uid = make_user()[0]
    ok, pid = store.save_detection(TEXT, det.analyze(TEXT), user_id=uid, run_id=f"leg-{uid}")
    with store.engine.begin() as c:
        c.execute(update(detections).where(detections.c.public_id == pid).values(user_id=None))     # simulate a pre-accounts row
    assert store.get_detection(pid, user_id=uid) is None and store.count_detections(user_id=uid) == 0
    assert pid in [r["public_id"] for r in store.legacy_list(500)]
