import os
from dataclasses import dataclass

from pipecat.services.llm_service import FunctionCallParams

from backend import auth, bookings
from backend.audit import log_event

# Calibrated on 18 test questions (calibrate_kb.py): 0.55 keeps all 11 answerable ones
# but blocks only 3 of 7 unanswerable ones, so the model must also check the facts.
KB_MIN_SCORE = float(os.getenv("KB_MIN_SCORE", "0.55"))


@dataclass
class Session:
    """Per-call state. `customer` is set ONLY by a successful verify_caller."""

    customer: dict | None = None


NOT_VERIFIED = {"ok": False, "error": "NOT_VERIFIED"}


def _public(result: dict) -> dict:
    """What the model sees: no internal ids beyond what it needs."""
    if not result["ok"]:
        return result
    a = result["appointment"]
    return {
        "ok": True,
        "appointment_id": a["id"],
        "time": a["start_time"],
        "status": a["status"],
    }


def build_tools(profile: dict, kb, session: Session) -> list:
    def _audit(name: str, result: dict) -> None:
        cid = session.customer["id"] if session.customer else None
        detail = "ok" if result.get("ok") else f"fail:{result.get('error', '')}"
        log_event(f"tool:{name}", cid, detail)

    async def verify_caller(params: FunctionCallParams, phone: str, pin: str):
        """Verify the caller's identity. Required before any booking, rescheduling or cancelling.

        Args:
            phone: The phone number the customer registered with, digits only.
            pin: The customer's 4-digit PIN.
        """
        result = auth.verify_caller(phone, pin)
        if result["ok"]:
            session.customer = result["customer"]
            await params.result_callback({"ok": True, "name": result["customer"]["name"]})
        else:
            await params.result_callback(result)

    async def register_customer(
        params: FunctionCallParams, name: str, phone: str, pin: str, confirmed: bool
    ):
        """Register a first-time caller. First read the name and phone number back and wait for a yes.

        Args:
            name: The caller's name.
            phone: 10-digit phone number, digits only.
            pin: A new 4-digit PIN chosen by the caller.
            confirmed: True only if the caller has just confirmed the name and number.
        """
        if not confirmed:
            return await params.result_callback({"ok": False, "error": "CONFIRMATION_REQUIRED"})
        result = auth.register_customer(name, phone, pin)
        if result["ok"]:
            session.customer = result["customer"]  # now verified for this call
            return await params.result_callback({"ok": True, "name": result["customer"]["name"]})
        await params.result_callback(result)

    async def search_knowledge(params: FunctionCallParams, question: str):
        """Look up approved business information such as hours, services, location, payments and policies. Use it for every factual question about the business. Always pass the question in English.

        Args:
            question: The customer's question, translated into English.
        """
        hits = [h for h in kb.search(question, top_k=2) if h["score"] >= KB_MIN_SCORE]
        if not hits:
            await params.result_callback(
                {
                    "found": False,
                    "note": "No approved information. Do not guess. Say you do not have that information and offer a human.",
                }
            )
        else:
            await params.result_callback(
                {
                    "found": True,
                    "facts": [h["text"] for h in hits],
                    "note": "Answer only if these facts directly answer the question. Otherwise say you do not have that information.",
                }
            )

    async def list_available_slots(params: FunctionCallParams, date: str = ""):
        """List open appointment times.

        Args:
            date: Optional day to filter by, in YYYY-MM-DD format. Leave empty for the earliest openings.
        """
        slots = bookings.list_available_slots(1000)
        if date:
            slots = [s for s in slots if s["start_time"].startswith(date)]
        slots = slots[:8]
        await params.result_callback(
            {"slots": [{"slot_id": s["id"], "time": s["start_time"]} for s in slots]}
        )

    async def get_my_appointments(params: FunctionCallParams):
        """List the verified caller's upcoming confirmed appointments."""
        if not session.customer:
            return await params.result_callback(NOT_VERIFIED)
        appts = bookings.list_customer_appointments(session.customer["id"])
        await params.result_callback(
            {"appointments": [{"appointment_id": a["id"], "time": a["start_time"]} for a in appts]}
        )

    async def book_appointment(params: FunctionCallParams, slot_id: int):
        """Book an appointment for the verified caller. Only tell the caller it is booked if the result has ok true.

        Args:
            slot_id: The slot_id from list_available_slots.
        """
        if not session.customer:
            return await params.result_callback(NOT_VERIFIED)
        result = bookings.book_appointment(session.customer["id"], slot_id)
        _audit("book", result)
        await params.result_callback(_public(result))

    async def reschedule_appointment(
        params: FunctionCallParams, appointment_id: int, new_slot_id: int
    ):
        """Move one of the verified caller's appointments to a new slot. Only confirm if the result has ok true.

        Args:
            appointment_id: The appointment_id from get_my_appointments.
            new_slot_id: The slot_id of the new time, from list_available_slots.
        """
        if not session.customer:
            return await params.result_callback(NOT_VERIFIED)
        result = bookings.reschedule_appointment(
            session.customer["id"], appointment_id, new_slot_id
        )
        _audit("reschedule", result)
        await params.result_callback(_public(result))

    async def cancel_appointment(
        params: FunctionCallParams, appointment_id: int, confirmed: bool
    ):
        """Cancel one of the verified caller's appointments. First ask the caller to confirm, then call this with confirmed true. Only say it is cancelled if the result has ok true.

        Args:
            appointment_id: The appointment_id from get_my_appointments.
            confirmed: True only if the caller has just said yes to cancelling.
        """
        if not session.customer:
            return await params.result_callback(NOT_VERIFIED)
        if not confirmed:
            return await params.result_callback({"ok": False, "error": "CONFIRMATION_REQUIRED"})
        result = bookings.cancel_appointment(session.customer["id"], appointment_id)
        _audit("cancel", result)
        await params.result_callback(_public(result))

    async def request_human_handoff(params: FunctionCallParams, reason: str, summary: str):
        """Transfer the caller to a human. Use when the caller asks for a person or when you cannot help.

        Args:
            reason: Short reason for the transfer.
            summary: One or two sentences summarising the call so far, for the human agent.
        """
        cid = session.customer["id"] if session.customer else None
        log_event("handoff", cid, f"{reason} | {summary}"[:500])
        if os.getenv("SIMULATE_HANDOFF_FAILURE") == "1":
            return await params.result_callback(
                {
                    "transferred": False,
                    "error": "NO_AGENT_AVAILABLE",
                    "note": "Apologise, offer to take a message, and say the team will call back.",
                }
            )
        await params.result_callback(
            {
                "transferred": True,
                "message": profile.get("handoff_message", "Transferring you to a human agent."),
            }
        )

    return [
        verify_caller,
        search_knowledge,
        register_customer,
        list_available_slots,
        get_my_appointments,
        book_appointment,
        reschedule_appointment,
        cancel_appointment,
        request_human_handoff,
    ]