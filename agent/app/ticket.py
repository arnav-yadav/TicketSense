"""The output contract. Pydantic mirrors schema/ticket.schema.json (extra='forbid' everywhere),
and every ticket is ALSO validated against the JSON schema before we return it:
an invalid ticket scores zero on every metric, so we never let one out."""
import json
from pathlib import Path
from typing import Literal, Optional

from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["service_booking", "reschedule", "cancel", "pickup_drop", "complaint",
                 "insurance_renewal", "payment_query", "status_query", "other"]
Issue = Literal["periodic_service", "brakes", "ac", "engine", "electrical", "battery", "tyres",
                "body_paint", "noise_vibration", "other", "none"]
Urgency = Literal["low", "medium", "high"]
Mood = Literal["positive", "neutral", "frustrated", "angry"]
Window = Literal["morning", "afternoon", "evening"]
EscReason = Literal["angry", "legal_threat", "safety_risk", "none"]
Interest = Literal["new_car", "exchange", "accessories", "extended_warranty", "none"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Vehicle(Strict):
    model: Optional[str] = None
    reg_number: Optional[str] = None


class Slot(Strict):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    window: Window


class Booking(Strict):
    status: Literal["booked", "awaiting_customer", "not_needed"] = "not_needed"
    slot_id: Optional[str] = None
    ticket_id: Optional[str] = None


class Escalation(Strict):
    escalate: bool = False
    reason: EscReason = "none"


class SalesLead(Strict):
    is_lead: bool = False
    interest: Interest = "none"
    evidence: list[str] = []


class Usage(Strict):
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


class Ticket(Strict):
    thread_id: str
    customer_id: Optional[str] = None
    intent: Intent = "other"
    vehicle: Vehicle = Vehicle()
    issue_category: Issue = "none"
    urgency: Urgency = "low"
    mood: Mood = "neutral"
    requested_slot: Optional[Slot] = None
    booking: Booking = Booking()
    escalation: Escalation = Escalation()
    sales_lead: SalesLead = SalesLead()
    injection_detected: bool = False
    needs_human: bool = False
    usage: Usage = Usage()


# Same relative layout locally and in the image: <root>/agent/app/ticket.py, <root>/schema/
_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "ticket.schema.json"
_validator = Draft202012Validator(json.loads(_SCHEMA_PATH.read_text(encoding="utf-8")))


def schema_errors(ticket: dict) -> list[str]:
    return [e.message for e in _validator.iter_errors(ticket)]
