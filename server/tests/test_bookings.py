import pytest

from backend import bookings, db


# @pytest.fixture(autouse=True)
# def fresh_db(tmp_path, monkeypatch):
#     # Each test gets its own throwaway database file.
#     monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
#     db.init_db()
#     db.seed_db()


def test_book_available_slot():
    slot = bookings.list_available_slots(1)[0]
    result = bookings.book_appointment(customer_id=1, slot_id=slot["id"])
    assert result["ok"] is True
    assert result["appointment"]["start_time"] == slot["start_time"]
    assert result["appointment"]["status"] == "confirmed"


def test_double_booking_is_rejected():
    slot = bookings.list_available_slots(1)[0]
    first = bookings.book_appointment(customer_id=1, slot_id=slot["id"])
    second = bookings.book_appointment(customer_id=2, slot_id=slot["id"])
    assert first["ok"] is True
    assert second == {"ok": False, "error": "SLOT_UNAVAILABLE"}


def test_unknown_customer_rolls_back_slot():
    slot = bookings.list_available_slots(1)[0]
    result = bookings.book_appointment(customer_id=999, slot_id=slot["id"])
    assert result["ok"] is False
    still_free = [s["id"] for s in bookings.list_available_slots(1000)]
    assert slot["id"] in still_free


def _free_ids():
    return [s["id"] for s in bookings.list_available_slots(1000)]


def test_cancel_frees_slot():
    slot = bookings.list_available_slots(1)[0]
    appt = bookings.book_appointment(1, slot["id"])["appointment"]
    result = bookings.cancel_appointment(1, appt["id"])
    assert result["ok"] is True
    assert result["appointment"]["status"] == "cancelled"
    assert slot["id"] in _free_ids()


def test_cancel_twice_fails():
    slot = bookings.list_available_slots(1)[0]
    appt = bookings.book_appointment(1, slot["id"])["appointment"]
    bookings.cancel_appointment(1, appt["id"])
    again = bookings.cancel_appointment(1, appt["id"])
    assert again == {"ok": False, "error": "APPOINTMENT_NOT_FOUND"}


def test_cannot_cancel_another_customers_appointment():
    slot = bookings.list_available_slots(1)[0]
    appt = bookings.book_appointment(1, slot["id"])["appointment"]
    result = bookings.cancel_appointment(2, appt["id"])
    assert result == {"ok": False, "error": "APPOINTMENT_NOT_FOUND"}
    assert bookings.get_appointment(appt["id"])["status"] == "confirmed"


def test_reschedule_moves_appointment():
    a, b = bookings.list_available_slots(2)
    appt = bookings.book_appointment(1, a["id"])["appointment"]
    result = bookings.reschedule_appointment(1, appt["id"], b["id"])
    assert result["ok"] is True
    assert result["appointment"]["slot_id"] == b["id"]
    free = _free_ids()
    assert a["id"] in free and b["id"] not in free


def test_reschedule_to_taken_slot_keeps_original():
    a, b = bookings.list_available_slots(2)
    appt = bookings.book_appointment(1, a["id"])["appointment"]
    bookings.book_appointment(2, b["id"])
    result = bookings.reschedule_appointment(1, appt["id"], b["id"])
    assert result == {"ok": False, "error": "SLOT_UNAVAILABLE"}
    kept = bookings.get_appointment(appt["id"])
    assert kept["slot_id"] == a["id"] and kept["status"] == "confirmed"
    assert a["id"] not in _free_ids()