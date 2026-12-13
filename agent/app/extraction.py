"""What the reader (LLM, or rules when the LLM is down) extracts from a thread.

These are facts about the TEXT only: the reader never sees the customer DB and never decides
policy (booking, urgency, escalation priority). policy.py turns Extraction + DB facts into a ticket.
Quote fields come before the label they justify, so a model 'reasons' with evidence first.
"""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

from .ticket import EscReason, Intent, Interest, Issue, Mood, Window


class SlotAsk(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phrase: str                     # customer's words, e.g. "kal shaam"
    date: Optional[str] = None      # YYYY-MM-DD, resolved against the message's own date
    window: Optional[Window] = None
    injected: bool = False          # only found in a message that also carries an injection: never auto-book


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent = "other"
    issue_category: Issue = "none"
    mood: Mood = "neutral"
    esc_quote: Optional[str] = None
    esc_reason: EscReason = "none"
    lead_quotes: list[str] = []
    lead_interest: Interest = "none"
    inj_quote: Optional[str] = None
    injection: bool = False
    slot: Optional[SlotAsk] = None          # FINAL slot the customer asked for, or None
    reschedule_without_date: bool = False   # "next week kabhi bhi, confirm karungi"
    deadline_date: Optional[str] = None     # a customer-stated deadline (not a slot)
    deadline_kind: Literal["none", "today", "this_week", "no_rush"] = "none"
    regs_mentioned: list[str] = []          # normalised, incl. spoken plates
    models_mentioned: list[str] = []        # the customer's car(s) in focus, as written
    self_name: Optional[str] = None
    source: Literal["llm", "rules"] = "rules"
