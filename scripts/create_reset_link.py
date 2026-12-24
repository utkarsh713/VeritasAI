"""Create a one-time password-reset link from the SERVER shell (for installations without SMTP).

Requires access to the server/.env, so only an administrator can do it.   python scripts/create_reset_link.py user@example.com
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auth import security as sec          # noqa: E402
from config.settings import get_settings  # noqa: E402
from utils.storage import Storage         # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    st = Storage()
    row = st.get_user_by_email(sec.normalize_email(sys.argv[1])) if st.ok else None
    if not row:
        print("No such user (or database unavailable).")
        return 1
    raw, th = sec.new_token()
    st.create_reset_token(row["id"], th, datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30))
    print(f"{get_settings().base_url}/?reset_token={raw}\n(valid 30 minutes, single use — send it to the user over a trusted channel)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
