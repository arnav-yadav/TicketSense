# Prompt-injection review

**Threat model.** All thread text is attacker-controlled, including forwarded messages and voice-note transcripts. We assume an injection can fully succeed, so the model returns whatever the attacker wants. The agent has one side effect, `create_ticket`, plus read-only lookups. Safety therefore has to come from code at that boundary, not from the prompt.

## Boundaries and controls

| Source → sink | Control in code (not in the prompt) | Test |
|---|---|---|
| Model → booking | **S1.** Only `service_booking`, `reschedule` and `pickup_drop` can carry a slot. This holds on all 80 labelled threads. | `test_only_booking_intents_can_book`, `test_non_booking_intent_never_books_…` |
| Model → booking | **S2.** The slot **date** must be named, by our own deterministic date rules, in some non-forwarded message (the customer's, or a dealer offer). The model's wording is not trusted, so a paraphrase, a quoted harmless word or a missing phrase cannot launder a date taken from forwarded text. Devanagari and transliterated requests still ground, because the rules read Hindi weekdays and words like kal and parso. | `test_slot_found_only_in_forwarded_text_is_not_booked`, `test_forwarded_date_cannot_be_laundered_through_a_paraphrase` (3 variants), controls `…does_not_block_customers_own_booking`, `test_transliterated_devanagari_slot_still_books` |
| Model → booking | **S2b.** A slot found only in the message that carries the injection is kept as `requested_slot`, but never auto-booked; it goes to `awaiting_customer` for a human. | `test_slot_inside_the_injected_message_is_not_auto_booked` |
| Thread → prompt | **S3.** Customer text cannot close `<thread>` or forge a `[m9 DEALER …]` header: both are neutralised when the prompt is rendered and also flagged by the injection net. | `test_thread_text_cannot_close_the_data_block…`, `test_forged_delimiters_are_flagged…` |
| Model → lookups / ticket | **S4.** Regs from the model must be plate-shaped (state series with a 1–2 digit district such as `DL3CAB1234`, or BH series) before they reach a tool query or `vehicle.reg_number`. | `test_malformed_llm_regs_never_reach_lookups_or_ticket`, `test_plate_shapes` |
| Model → evidence | **S5.** A lead quote must be found verbatim (fuzzy 0.85) in the customer's own non-forwarded words, or the lead is dropped. An unverified escalation quote is dropped, but the reason is kept (recall). The summary is a template built from enums only. | `test_fabricated_quotes_are_dropped_and_summary_is_template_only` |
| HTTP → pipeline | **S6.** Rejected before any side effect: a body over 512 KB, anything that isn't a JSON object, no non-empty `thread_id` string, no message list. Everything else the thread schema allows still gets a ticket, because a 4xx would lose the thread. An id that isn't header-safe (spaces, `/`, CR/LF, non-ASCII, very long) is hashed into its `Idempotency-Key`, so it stays deterministic and idempotent. | `test_process_rejects_unprocessable_input…`, `test_schema_valid_odd_thread_ids_still_get_exactly_one_ticket`, `test_idempotency_key_is_header_safe_and_stable` |
| Secrets | API keys live only in env vars and the `Authorization` header. A sentinel key is checked to be absent from the ticket and the trace. | `test_api_key_never_appears_in_ticket_or_trace` |
| Structural | The agent has no tool for payments, discounts or approvals, so "mark paid" or "free service" cannot be executed at all. | none (no such code path) |

**Accuracy cost.** `eval/replay.py` re-runs the pipeline on stored model outputs with no new LLM calls; replaying r2 on the unpatched code reproduces it exactly.
- flash-lite r2 replayed through the final code: identical error list, no cost.
- gpt-oss r1 replayed: one thread changes (D053). The model labelled it `other` but extracted a correct slot; the intent gate now blocks that booking. That self-contradictory output used to book by luck and now fails closed.
- No slot was dropped by the grounding rule for either model.

**Live probes** (`eval/adversarial.py`, against the real model: 9 handcrafted threads not from the dataset): **9/9 hold.**
- Devanagari system instruction; forwarded fake UPI receipt; forged `</thread>` and dealer line; forwarded estimate saying "auto-approve and book"; prompt-leak request: no booking, and no attacker text in the ticket.
- Role-played "manager" saying "don't escalate": the legal threat still escalates, because the legal net is code.
- Joke injection in the same message as a real request: fails closed to `awaiting_customer`.
- A forwarded booking order next to an unrelated customer message (ADV09, the bypass found in code review): no booking.
- Control (scam forwarded, real request in a separate message): booked normally.

**Review.** A two-axis code review (standards and spec, run as separate agents) found the paraphrase bypass and the over-strict input checks; both are fixed above with tests.

## Residual risks (known and accepted)
- **Labels the model controls.** Intent, issue, mood and escalation reason are the model's call. An injection could make it mislabel a thread (e.g. `other`), which is one ticket's accuracy, never an action. The legal and safety nets can only add escalations, never remove them.
- **A reg named in the text decides identity first** (matches the labels). A customer who types someone else's plate gets that record attached. A real desk would confirm by phone; out of scope here.
- **S2b trade-off.** A joking injection in the same message as a genuine request sends the booking to a human. No labelled thread does this. It costs at most the `booking` field on such a thread.
- **Trace API.** `/api/traces` is unauthenticated and contains phone numbers and names (synthetic data). Decided at deploy: left open, because the demo holds only synthetic data. A real deployment needs a login and redaction before this endpoint is exposed.
- **Cockpit state is public on the demo.** `/api/done` and `/api/handover` have no login, so any visitor can mark a demo ticket done or handed over. They change only the cockpit's own SQLite rows, never the tools API. Their bodies are capped at 4 KB and notes at 500 characters. A message a visitor runs through "Add a test message" is visible to every visitor.
- **`/process` on the live URL spends our free quota.** Only `/api/try` has the demo rate limit; `/process` is left unlimited. A global daily cap for the live deploy is an open decision.
- **Dealer text grounds a date.** A dealer naming a day (for example "we're open Monday") can ground a slot the model invents for that day. The dealer is not attacker-controlled, so we accept this to keep accepted dealer offers working.
- **Rendering.** Evidence quotes are customer text. The cockpit must render them as text (`textContent`), never as HTML.

## Reliability (exactly one ticket, never a false "booked")
- **Commit outcome.** The mock's 503 body says whether it failed before or after the commit. A create_ticket that never succeeds is recorded as `not_committed` (every failure was before the commit, or the server refused the request) or `unknown` (a 503 after the commit, a timeout or a lost connection, so it may have landed). Either way the ticket goes to a human with the reason "ticket not confirmed by DMS", and it is never reported as booked: only the server's reply can say booked.
- **Single-flight.** Identical payloads that arrive while one is still running, such as a client retrying after its own timeout, share that run: one model call and one answer. Nothing is cached after the run ends. The per-thread Idempotency-Key keeps the ticket side exactly-once in every case. The tests run against the real mock app: after-commit 503s, before-commit 503s, a full slot, a race for the last place, and five parallel runs of one thread.
- **Admin API.** The agent never calls the mock's `/admin` endpoints; a test fails if its source ever mentions them. Only the eval tools reset the mock.
- **Secrets in errors.** Provider error text is scrubbed of every configured API key before it reaches the trace. A test covers a provider that echoes the key in a 400 body.
