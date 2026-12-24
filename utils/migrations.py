"""Safe, idempotent schema upgrades.  Never drops tables or columns.

* v1  baseline: the original ``detections`` table (created for new databases, adopted as-is for old ones)
* v2  accounts: users, sessions, login attempts, reset tokens, bookmarks, feedback + ``detections.user_id``

Old rows keep ``user_id = NULL`` ("legacy").  They are **not** assigned to any user; ordinary users can never
read them, only an administrator can (see ``Storage.legacy_*``).
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import inspect, insert, select, text
from sqlalchemy.engine import Engine

from utils.schema import detections, metadata, schema_migrations

log = logging.getLogger(__name__)
LATEST = 2


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _applied(conn) -> set:
    return {r[0] for r in conn.execute(select(schema_migrations.c.version))}


def _mark(conn, version: int, description: str) -> None:
    conn.execute(insert(schema_migrations).values(version=version, description=description, applied_at=_now()))


def run_migrations(engine: Engine) -> int:
    """Bring the database up to ``LATEST``.  Returns the number of migrations applied."""
    applied_now = 0
    schema_migrations.create(engine, checkfirst=True)
    with engine.begin() as conn:
        done = _applied(conn)
    insp = inspect(engine)

    if 1 not in done:
        detections.create(engine, checkfirst=True)                     # baseline table (no-op for existing databases)
        with engine.begin() as conn:
            _mark(conn, 1, "baseline detections table")
        applied_now += 1

    if 2 not in done:
        # new tables first (users must exist before tables referencing it)
        metadata.create_all(engine, checkfirst=True)
        insp = inspect(engine)
        cols = {c["name"] for c in insp.get_columns("detections")}
        if "user_id" not in cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE detections ADD COLUMN user_id BIGINT NULL" if engine.dialect.name == "mysql"
                                  else "ALTER TABLE detections ADD COLUMN user_id INTEGER NULL"))
        idx = {i["name"] for i in inspect(engine).get_indexes("detections")}
        if "ix_detections_user_id" not in idx:
            with engine.begin() as conn:
                conn.execute(text("CREATE INDEX ix_detections_user_id ON detections (user_id)"))
        with engine.begin() as conn:
            _mark(conn, 2, "accounts: users, sessions, bookmarks, feedback, reset tokens, detections.user_id")
        applied_now += 1
        log.info("Database migrated to version 2")
    else:
        metadata.create_all(engine, checkfirst=True)                   # cheap safety net for partially created databases
    return applied_now
