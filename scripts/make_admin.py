"""Grant or revoke administrator rights (server-side only – there is no way to become admin from the web UI).

    python scripts/make_admin.py user@example.com
    python scripts/make_admin.py user@example.com --revoke
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auth.security import normalize_email  # noqa: E402
from utils.storage import Storage           # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("email")
    ap.add_argument("--revoke", action="store_true")
    a = ap.parse_args()
    st = Storage()
    if not st.ok:
        print("Database not available:", st.status.mysql_error)
        return 1
    ok = st.set_admin(normalize_email(a.email), not a.revoke)
    print(("Updated " if ok else "No such user: ") + a.email)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
