import hashlib
import sqlite3
from datetime import date, timedelta
from pathlib import Path
import os


BUSINESS = os.getenv("BUSINESS", "glow_clinic")
DB_NAME = "voice_agent.db" if BUSINESS == "glow_clinic" else f"{BUSINESS}.db"
DB_PATH = Path(__file__).resolve().parent.parent / DB_NAME

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL UNIQUE,
    pin_hash  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS slots (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    start_time TEXT NOT NULL UNIQUE,          -- 'YYYY-MM-DD HH:MM'
    status     TEXT NOT NULL DEFAULT 'available'
               CHECK (status IN ('available', 'booked'))
);

CREATE TABLE IF NOT EXISTS appointments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    slot_id     INTEGER NOT NULL REFERENCES slots(id),
    status      TEXT NOT NULL DEFAULT 'confirmed'
                CHECK (status IN ('confirmed', 'cancelled')),
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    event       TEXT NOT NULL,
    customer_id INTEGER,
    details     TEXT NOT NULL DEFAULT ''
);
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_pin(pin: str) -> str:
    # Demo-grade hashing. We'll note this in the security section of the report.
    return hashlib.sha256(pin.encode()).hexdigest()


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(SCHEMA)


def slot_times(open_time: str, last_start: str, slot_minutes: int) -> list[str]:
    def to_min(t: str) -> int:
        h, m = t.split(":")
        return int(h) * 60 + int(m)

    times = []
    t = to_min(open_time)
    while t <= to_min(last_start):
        times.append(f"{t // 60:02d}:{t % 60:02d}")
        t += slot_minutes
    return times


def seed_db(open_time="10:00", last_start="16:00", slot_minutes=60, days_ahead=5) -> None:
    with get_connection() as conn:
        if conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO customers (name, phone, pin_hash) VALUES (?, ?, ?)",
                [
                    ("Asha Patel", "9000000001", hash_pin("1234")),
                    ("Rohan Mehta", "9000000002", hash_pin("5678")),
                ],
            )
        if conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0] == 0:
            rows = []
            for day_offset in range(1, days_ahead + 1):
                d = date.today() + timedelta(days=day_offset)
                for t in slot_times(open_time, last_start, slot_minutes):  # 10:00 to 16:00
                    rows.append((f"{d.isoformat()} {t}",))
            conn.executemany("INSERT INTO slots (start_time) VALUES (?)", rows)


if __name__ == "__main__":
    init_db()
    seed_db()
    with get_connection() as conn:
        for table in ("customers", "slots", "appointments", "audit_log"):
            n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"{table}: {n} rows")