from contextlib import closing

from backend.db import get_connection


def log_event(event: str, customer_id: int | None = None, details: str = "") -> None:
    with closing(get_connection()) as conn, conn:
        conn.execute(
            "INSERT INTO audit_log (event, customer_id, details) VALUES (?, ?, ?)",
            (event, customer_id, details),
        )