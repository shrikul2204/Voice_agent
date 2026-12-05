import sqlite3
from contextlib import closing

from backend.db import get_connection

class _Abort(Exception):
    """Raised inside a transaction to roll everything back with a clean error code."""

    def __init__(self, code: str):
        self.code = code


def list_available_slots(limit: int = 10) -> list[dict]:
    with closing(get_connection()) as conn:
        rows = conn.execute(
            "SELECT id, start_time FROM slots "
            "WHERE status = 'available' ORDER BY start_time LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_appointment(appointment_id: int) -> dict | None:
    with closing(get_connection()) as conn:
        row = conn.execute(
            "SELECT a.id, a.customer_id, a.slot_id, a.status, s.start_time "
            "FROM appointments a JOIN slots s ON s.id = a.slot_id "
            "WHERE a.id = ?",
            (appointment_id,),
        ).fetchone()
    return dict(row) if row else None


def book_appointment(customer_id: int, slot_id: int) -> dict:
    try:
        with closing(get_connection()) as conn, conn:
            cur = conn.execute(
                "UPDATE slots SET status = 'booked' "
                "WHERE id = ? AND status = 'available'",
                (slot_id,),
            )
            if cur.rowcount == 0:
                return {"ok": False, "error": "SLOT_UNAVAILABLE"}
            cur = conn.execute(
                "INSERT INTO appointments (customer_id, slot_id) VALUES (?, ?)",
                (customer_id, slot_id),
            )
            appointment_id = cur.lastrowid
    except sqlite3.Error:
        return {"ok": False, "error": "DB_ERROR"}

    # Verify AFTER the commit, using a fresh connection.
    confirmed = get_appointment(appointment_id)
    if confirmed is None or confirmed["status"] != "confirmed":
        return {"ok": False, "error": "VERIFY_FAILED"}
    return {"ok": True, "appointment": confirmed}


def cancel_appointment(customer_id: int, appointment_id: int) -> dict:
    try:
        with closing(get_connection()) as conn, conn:
            row = conn.execute(
                "SELECT slot_id FROM appointments "
                "WHERE id = ? AND customer_id = ? AND status = 'confirmed'",
                (appointment_id, customer_id),
            ).fetchone()
            if row is None:
                raise _Abort("APPOINTMENT_NOT_FOUND")
            cur = conn.execute(
                "UPDATE appointments SET status = 'cancelled' "
                "WHERE id = ? AND status = 'confirmed'",
                (appointment_id,),
            )
            if cur.rowcount == 0:
                raise _Abort("APPOINTMENT_NOT_FOUND")
            conn.execute(
                "UPDATE slots SET status = 'available' WHERE id = ?",
                (row["slot_id"],),
            )
    except _Abort as e:
        return {"ok": False, "error": e.code}
    except sqlite3.Error:
        return {"ok": False, "error": "DB_ERROR"}

    confirmed = get_appointment(appointment_id)
    if confirmed is None or confirmed["status"] != "cancelled":
        return {"ok": False, "error": "VERIFY_FAILED"}
    return {"ok": True, "appointment": confirmed}


def reschedule_appointment(
    customer_id: int, appointment_id: int, new_slot_id: int
) -> dict:
    try:
        with closing(get_connection()) as conn, conn:
            row = conn.execute(
                "SELECT slot_id FROM appointments "
                "WHERE id = ? AND customer_id = ? AND status = 'confirmed'",
                (appointment_id, customer_id),
            ).fetchone()
            if row is None:
                raise _Abort("APPOINTMENT_NOT_FOUND")
            old_slot_id = row["slot_id"]
            if old_slot_id == new_slot_id:
                raise _Abort("SAME_SLOT")

            cur = conn.execute(
                "UPDATE slots SET status = 'booked' "
                "WHERE id = ? AND status = 'available'",
                (new_slot_id,),
            )
            if cur.rowcount == 0:
                raise _Abort("SLOT_UNAVAILABLE")

            cur = conn.execute(
                "UPDATE appointments SET slot_id = ? "
                "WHERE id = ? AND status = 'confirmed'",
                (new_slot_id, appointment_id),
            )
            if cur.rowcount == 0:
                raise _Abort("APPOINTMENT_NOT_FOUND")

            conn.execute(
                "UPDATE slots SET status = 'available' WHERE id = ?",
                (old_slot_id,),
            )
    except _Abort as e:
        return {"ok": False, "error": e.code}
    except sqlite3.Error:
        return {"ok": False, "error": "DB_ERROR"}

    confirmed = get_appointment(appointment_id)
    if (
        confirmed is None
        or confirmed["status"] != "confirmed"
        or confirmed["slot_id"] != new_slot_id
    ):
        return {"ok": False, "error": "VERIFY_FAILED"}
    return {"ok": True, "appointment": confirmed}

def list_customer_appointments(customer_id: int) -> list[dict]:
    with closing(get_connection()) as conn:
        rows = conn.execute(
            "SELECT a.id, a.slot_id, a.status, s.start_time "
            "FROM appointments a JOIN slots s ON s.id = a.slot_id "
            "WHERE a.customer_id = ? AND a.status = 'confirmed' "
            "ORDER BY s.start_time", 
            (customer_id,),     
        ).fetchall()
    return [dict(r) for r in rows]
