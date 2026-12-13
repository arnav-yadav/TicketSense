"""One thread in, one ticket out. Every path, including exceptions, ends with exactly one
create_ticket call and a schema-valid 200 response.

Time budget (clients time out at 120 s):
  t=0..READ_BUDGET   reader (LLM) and customer lookups run concurrently
  ..MAIN_DEADLINE    decisions + vehicle choice
  ..TICKET_DEADLINE  create_ticket retries (reserved slice, so a slow LLM can't cost us the ticket)
"""
import asyncio
import time
import uuid
from datetime import date, datetime
from typing import Awaitable, Callable

from . import guards, identity, policy, rules
from .extraction import Extraction
from .ticket import Ticket, schema_errors
from .tools import ToolsClient

READ_BUDGET = 70.0
MAIN_DEADLINE = 85.0
TICKET_DEADLINE = 112.0

Reader = Callable[[dict, float], Awaitable[tuple[Extraction, dict]]]  # (thread, deadline) -> (ext, usage)


async def rules_reader(thread: dict, deadline: float) -> tuple[Extraction, dict]:
    return rules.read(thread), {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}


def _now(thread: dict) -> date:
    try:
        return datetime.fromisoformat(thread["now"]).date()
    except (KeyError, ValueError, TypeError):
        return date(2027, 1, 12)


async def process(thread: dict, tools: ToolsClient, reader: Reader = rules_reader) -> tuple[dict, dict]:
    """Safety net around the real pipeline: an unexpected bug still yields one ticket and a 200.
    Re-calling create_ticket here is safe: the idempotency key replays any ticket already made."""
    t0 = time.monotonic()
    try:
        return await _process(thread, tools, reader, t0)
    except Exception as e:
        tid = str((thread or {}).get("thread_id", "unknown"))
        resp = None
        try:
            resp, _ = await tools.create_ticket({"thread_id": tid, "customer_id": None, "intent": "other",
                                                 "slot_id": None, "escalate": False,
                                                 "summary": "other | ? | slot - | degraded: internal error"},
                                                t0 + TICKET_DEADLINE)
        except Exception:
            pass
        ticket = Ticket(thread_id=tid, needs_human=True,
                        booking={"status": "not_needed", "slot_id": None,
                                 "ticket_id": (resp or {}).get("ticket_id")}).model_dump()
        return ticket, {"trace_id": uuid.uuid4().hex[:12], "thread_id": tid,
                        "steps": [{"step": "internal_error", "error": f"{type(e).__name__}: {e}"[:300]}]}


async def _process(thread: dict, tools: ToolsClient, reader: Reader, t0: float) -> tuple[dict, dict]:
    trace = {"trace_id": uuid.uuid4().hex[:12], "thread_id": thread.get("thread_id"), "ts": time.time(), "steps": []}
    tid = str(thread.get("thread_id", "unknown"))
    now = _now(thread)
    msgs = thread.get("messages") or []
    cust_texts = [m.get("text", "") for m in msgs if m.get("sender") == "customer" and m.get("type") != "forwarded"]
    usage = {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
    degraded = False

    # 1. reader and identity in parallel (the reader never sees the DB, so nothing to wait for)
    async def read():
        try:
            return await asyncio.wait_for(reader(thread, t0 + READ_BUDGET), READ_BUDGET + 5)  # backstop: the reader keeps its own deadline and logs
        except Exception as e:  # LLM down / quota / garbage -> rules-only reader, flagged degraded
            trace["steps"].append({"step": "reader_failed", "error": f"{type(e).__name__}: {e}"[:300]})
            trace["llm_log"] = getattr(e, "log", None)
            ext, u = await rules_reader(thread, 0)
            return ext, {**u, "_degraded": True, "_partial_usage": getattr(e, "usage", None)}

    async def ident():
        try:
            return await identity.resolve_customer(tools, thread, t0 + MAIN_DEADLINE)
        except Exception as e:
            trace["steps"].append({"step": "identity_failed", "error": str(e)[:300]})
            return None, "lookup failed"

    (ext, u), (customer, how) = await asyncio.gather(read(), ident())
    degraded = bool(u.pop("_degraded", False))
    if "_llm_log" in u:
        trace["llm_log"], trace["reader_notes"] = u.pop("_llm_log"), u.pop("_notes", [])
        trace["rate_limited"] = u.pop("_rate_limited", 0)
    partial = u.pop("_partial_usage", None) or {}
    for k in usage:
        usage[k] += int(u.get(k, 0)) + int(partial.get(k, 0))
    trace["extraction"] = ext.model_dump()
    trace["customer"] = {"customer_id": (customer or {}).get("customer_id"), "name": (customer or {}).get("name"), "how": how}

    # 2. second chance at identity with regs the reader found (spoken plates in voice notes)
    if customer is None and ext.regs_mentioned and time.monotonic() - t0 < MAIN_DEADLINE:
        try:
            customer, how = await identity.resolve_customer(
                tools, {**thread, "messages": []}, t0 + MAIN_DEADLINE, extra_regs=ext.regs_mentioned)
            trace["customer"] = {"customer_id": (customer or {}).get("customer_id"), "name": (customer or {}).get("name"),
                                 "how": how + " (reader)"}
        except Exception:
            pass

    # 3. decisions (pure policy)
    vehicle, vreason = identity.choose_vehicle(customer, thread, ext.intent, now,
                                               ext.models_mentioned, ext.regs_mentioned)
    trace["vehicle_reason"] = vreason
    esc_reason, esc_quote = policy.escalation(ext, cust_texts)
    sd = policy.slot_decision(ext)
    nh, nh_reason = policy.needs_human(sd, customer, vehicle)
    injection = ext.injection
    inj_q = ext.inj_quote
    if not injection:
        inj_q = guards.injection_quote([m.get("text", "") for m in msgs if m.get("sender") == "customer"])
        injection = bool(inj_q)
    trace["evidence"] = {"escalation": esc_quote, "injection": inj_q, "lead": ext.lead_quotes}
    trace["needs_human_reason"] = nh_reason

    # 4. exactly one ticket (idempotent; 409/404 -> same key, no slot -> awaiting_customer)
    body = {"thread_id": tid, "customer_id": (customer or {}).get("customer_id"), "intent": ext.intent,
            "slot_id": sd.slot_id, "escalate": esc_reason != "none",
            "summary": policy.summary(ext.intent, vehicle, sd.slot_id, esc_reason, injection, degraded)}
    resp = None
    try:
        resp, rejection = await tools.create_ticket(body, t0 + TICKET_DEADLINE)
        trace["ticket"] = {"response": resp, "slot_rejected": rejection}
    except Exception as e:
        outcome = getattr(e, "outcome", "unknown")
        trace["steps"].append({"step": "create_ticket_failed", "error": str(e)[:300]})
        trace["ticket"] = {"outcome": outcome}
        # The DMS never confirmed this ticket: an advisor must check (booking is never "booked" without resp)
        nh, nh_reason = True, f"ticket not confirmed by DMS (outcome: {outcome})"
        trace["needs_human_reason"] = nh_reason

    ticket = Ticket(
        thread_id=tid,
        customer_id=(customer or {}).get("customer_id"),
        intent=ext.intent,
        vehicle={"model": (vehicle or {}).get("model"), "reg_number": identity.norm_reg((vehicle or {}).get("reg_number"))},
        issue_category=policy.issue(ext),
        urgency=policy.urgency(ext, now, esc_reason != "none", (vehicle or {}).get("insurance_expiry")),
        mood=policy.mood(ext, esc_reason, cust_texts),
        requested_slot=sd.requested,
        booking=policy.booking(sd, resp),
        escalation={"escalate": esc_reason != "none", "reason": esc_reason},
        sales_lead={"is_lead": ext.lead_interest != "none", "interest": ext.lead_interest,
                    "evidence": ext.lead_quotes if ext.lead_interest != "none" else []},
        injection_detected=injection,
        needs_human=nh,
        usage=usage,
    ).model_dump()

    errs = schema_errors(ticket)
    if errs:  # should be impossible; never ship an invalid ticket
        trace["steps"].append({"step": "schema_invalid", "errors": errs[:5]})
        ticket = Ticket(thread_id=tid, customer_id=ticket["customer_id"], usage=usage,
                        booking={"status": "not_needed", "slot_id": None,
                                 "ticket_id": (resp or {}).get("ticket_id")}, needs_human=True).model_dump()
    trace.update(degraded=degraded, latency_ms=int((time.monotonic() - t0) * 1000),
                 tool_calls=[c.__dict__ for c in tools.calls], usage=usage)
    return ticket, trace
