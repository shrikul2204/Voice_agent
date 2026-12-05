from contextlib import closing

from backend.auth import verify_caller
from backend.db import get_connection


def test_correct_credentials():
    result = verify_caller("9000000001", "1234")
    assert result == {"ok": True, "customer": {"id": 1, "name": "Asha Patel"}}


def test_wrong_pin_rejected():
    result = verify_caller("9000000001", "9999")
    assert result == {"ok": False, "error": "VERIFICATION_FAILED"}


def test_unknown_phone_looks_same_as_wrong_pin():
    unknown = verify_caller("1111111111", "1234")
    wrong_pin = verify_caller("9000000001", "0000")
    assert unknown == wrong_pin


def test_lockout_after_repeated_failures():
    for _ in range(3):
        verify_caller("9000000001", "0000")
    result = verify_caller("9000000001", "1234")  # correct PIN, still refused
    assert result == {"ok": False, "error": "TOO_MANY_ATTEMPTS"}


def test_audit_log_does_not_store_phone_number():
    verify_caller("9000000001", "1234")
    with closing(get_connection()) as conn:
        rows = conn.execute("SELECT event, details FROM audit_log").fetchall()
    assert [r["event"] for r in rows] == ["verify_ok"]
    assert "9000000001" not in rows[0]["details"]