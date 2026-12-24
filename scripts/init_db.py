"""Create the MySQL database/tables and verify the connection.

    python scripts/init_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils.storage import Storage  # noqa: E402


def main() -> int:
    st = Storage()
    s = st.status
    print(f"Backend : {s.label}\nTarget  : {s.target}\nStatus  : {s.message}")
    if s.mysql_error:
        print(f"MySQL   : {s.mysql_error}")
    if s.backend == "mysql":
        print("OK – tables are ready in MySQL.")
        return 0
    print("MySQL is NOT in use. Fix DB_* values in .env (see README).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
