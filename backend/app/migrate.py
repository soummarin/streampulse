"""Minimal versioned SQL migration runner (V###__name.sql, applied once, in order)."""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

import psycopg2

log = logging.getLogger("migrate")


def dsn_from_env() -> str:
    return (
        f"host={os.environ['POSTGRES_HOST']} port={os.environ.get('POSTGRES_PORT', '5432')} "
        f"dbname={os.environ['POSTGRES_DB']} user={os.environ['POSTGRES_USER']} "
        f"password={os.environ['POSTGRES_PASSWORD']}"
    )


def pending_migrations(directory: Path, applied: set[str]) -> list[Path]:
    files = sorted(directory.glob("V*__*.sql"))
    return [f for f in files if f.name not in applied]


def run(directory: Path, dsn: str) -> list[str]:
    conn = psycopg2.connect(dsn)
    done: list[str] = []
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
            cur.execute("SELECT pg_advisory_xact_lock(727274)")
            cur.execute("SELECT version FROM schema_migrations")
            applied = {r[0] for r in cur.fetchall()}
            for path in pending_migrations(directory, applied):
                log.info("applying %s", path.name)
                cur.execute(path.read_text())
                cur.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.name,))
                done.append(path.name)
    finally:
        conn.close()
    return done


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    directory = Path(os.environ.get("MIGRATIONS_DIR", "/app/migrations"))
    for attempt in range(1, 11):
        try:
            applied = run(directory, dsn_from_env())
            log.info("migrations complete, newly applied: %s", applied or "none")
            return 0
        except psycopg2.OperationalError as exc:
            log.warning("database not ready (%s/10): %s", attempt, exc)
            time.sleep(3)
    return 1


if __name__ == "__main__":
    sys.exit(main())
