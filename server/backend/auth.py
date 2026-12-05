import hashlib
import hmac
from contextlib import closing

from backend.audit import log_event
from backend.db import get_connection, hash_pin
import re
import sqlite3

MAX_FAILED_ATTEMPTS = 3
LOCKOUT_MINUTES = 15


def _phone_key(phone: str) -> str:
    # We log a short hash of the phone number, never the number itself.
    return hashlib.sha256(phone.encode()).hexdigest()[:16]


def verify_caller(phone: str, pin: str) -> dict:
    key = _phone_key(phone)

    with closing(get_connection()) as conn:
        failures = conn.execute(
            "SELECT COUNT(*) FROM audit_log "
            "WHERE event = 'verify_failed' AND details = ? "
            "AND ts >= datetime('now', ?)",
            (key, f"-{LOCKOUT_MINUTES} minutes"),
        ).fetchone()[0]
        row = conn.execute(
            "SELECT id, name, pin_hash FROM customers WHERE phone = ?",
            (phone,),
        ).fetchone()

    if failures >= MAX_FAILED_ATTEMPTS:
        log_event("verify_locked", details=key)
        return {"ok": False, "error": "TOO_MANY_ATTEMPTS"}

    if row is None or not hmac.compare_digest(row["pin_hash"], hash_pin(pin)):
        log_event("verify_failed", details=key)
        return {"ok": False, "error": "VERIFICATION_FAILED"}

    log_event("verify_ok", customer_id=row["id"], details=key)
    return {"ok": True, "customer": {"id": row["id"], "name": row["name"]}}

def register_customer(name: str, phone: str, pin: str) -> dict:
    name = name.strip()
    if not name or not re.fullmatch(r"[0-9]{10}", phone) or not re.fullmatch(r"[0-9]{4}", pin):
        return {"ok": False, "error": "INVALID_DETAILS"}
    try:
        with closing(get_connection()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO customers (name, phone, pin_hash) VALUES (?, ?, ?)",
                (name, phone, hash_pin(pin)),
            )
    except sqlite3.IntegrityError:  # phone is UNIQUE, so no overwriting
        return {"ok": False, "error": "PHONE_ALREADY_REGISTERED"}
    log_event("register_ok", customer_id=cur.lastrowid, details=_phone_key(phone))
    return {"ok": True, "customer": {"id": cur.lastrowid, "name": name}}