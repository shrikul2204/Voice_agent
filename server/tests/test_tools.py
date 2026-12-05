import asyncio

import pytest

from agent.tools import Session, build_tools

PHONE_ASHA, PIN_ASHA = "9000000001", "1234"
PHONE_ROHAN, PIN_ROHAN = "9000000002", "5678"


class FakeParams:
    def __init__(self):
        self.results = []

    async def result_callback(self, result):
        self.results.append(result)


class FakeKB:
    def search(self, question, top_k=2):
        score = 0.8 if "open" in question else 0.2
        return [{"title": "Hours", "text": "Open daily 10 AM to 6 PM.", "score": score}]


def make_tools():
    session = Session()
    tools = {t.__name__: t for t in build_tools({"handoff_message": "Front desk."}, FakeKB(), session)}
    return session, tools


def call(tools, name, **kwargs):
    params = FakeParams()
    asyncio.run(tools[name](params, **kwargs))
    return params.results[0]


def verify(tools, phone=PHONE_ASHA, pin=PIN_ASHA):
    return call(tools, "verify_caller", phone=phone, pin=pin)


def test_booking_requires_verification():
    _, tools = make_tools()
    assert call(tools, "book_appointment", slot_id=1) == {"ok": False, "error": "NOT_VERIFIED"}


def test_wrong_pin_does_not_verify():
    session, tools = make_tools()
    assert verify(tools, pin="0000")["ok"] is False
    assert session.customer is None


def test_full_flow_book_reschedule_cancel():
    _, tools = make_tools()
    assert verify(tools)["ok"] is True
    slots = call(tools, "list_available_slots")["slots"]
    booked = call(tools, "book_appointment", slot_id=slots[0]["slot_id"])
    assert booked["ok"] is True
    mine = call(tools, "get_my_appointments")["appointments"]
    assert len(mine) == 1
    moved = call(
        tools, "reschedule_appointment",
        appointment_id=mine[0]["appointment_id"], new_slot_id=slots[1]["slot_id"],
    )
    assert moved["ok"] is True and moved["time"] == slots[1]["time"]
    cancelled = call(
        tools, "cancel_appointment",
        appointment_id=mine[0]["appointment_id"], confirmed=True,
    )
    assert cancelled["ok"] is True and cancelled["status"] == "cancelled"


def test_cancel_needs_confirmation():
    _, tools = make_tools()
    verify(tools)
    slot = call(tools, "list_available_slots")["slots"][0]
    appt = call(tools, "book_appointment", slot_id=slot["slot_id"])
    result = call(tools, "cancel_appointment", appointment_id=appt["appointment_id"], confirmed=False)
    assert result == {"ok": False, "error": "CONFIRMATION_REQUIRED"}
    assert len(call(tools, "get_my_appointments")["appointments"]) == 1


def test_other_customer_cannot_cancel():
    _, tools1 = make_tools()
    _, tools2 = make_tools()
    verify(tools1)
    verify(tools2, PHONE_ROHAN, PIN_ROHAN)
    slot = call(tools1, "list_available_slots")["slots"][0]
    appt = call(tools1, "book_appointment", slot_id=slot["slot_id"])
    result = call(tools2, "cancel_appointment", appointment_id=appt["appointment_id"], confirmed=True)
    assert result == {"ok": False, "error": "APPOINTMENT_NOT_FOUND"}


def test_knowledge_threshold():
    _, tools = make_tools()
    assert call(tools, "search_knowledge", question="when do you open")["found"] is True
    assert call(tools, "search_knowledge", question="do you sell pizza")["found"] is False


def test_handoff_failure_is_reported_honestly(monkeypatch):
    _, tools = make_tools()
    monkeypatch.setenv("SIMULATE_HANDOFF_FAILURE", "1")
    result = call(tools, "request_human_handoff", reason="asked for human", summary="test")
    assert result["transferred"] is False