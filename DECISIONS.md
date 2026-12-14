# Decisions

## The model reads, code acts
One structured LLM call per thread extracts facts and verbatim quotes. It never sees the database. Code decides everything that acts: identity, vehicle, urgency, booking, escalation priority and `needs_human`. For the slot, the model lists every ask with its status and code picks the latest live one. A date is booked only if the date rules find it in a message that was not forwarded. Every path ends with exactly one idempotent ticket.

## Model
`gemini-3.5-flash-lite` is the primary and Groq's `gpt-oss-120b` the fallback. The rule was fixed before comparing: best accuracy on the dev split among free models with enough daily quota for a full evaluation. In that comparison flash-lite was clearly better on intent; the other differences were too small to claim. Groq's free daily token limit covers only about 80 threads, so it stays the fallback. The prompt was later refined on flash-lite's errors, which may favour it.

## Failures
- **Rate limits.** Requests are paced per model. A per-minute 429 is waited out only if the wait fits the thread's time budget; a per-day 429 opens a circuit breaker.
- **Timeouts.** Each model attempt is capped at 25 s, then the fallback takes over.
- **Fallback.** A second target, then rules only. The results were measured with Groq as that target; the hosted demo uses a second Gemini key, which covers a spent quota but not a Gemini outage. A rules-only ticket is marked `degraded` and still filed.
- **Tools.** Calls retry with backoff until a per-thread deadline, with one Idempotency-Key per thread. A ticket the server never confirms goes to a person and is never shown as booked.

## Keyword nets
Nets only add escalations, never remove one, and fire only on unmistakable phrases ("consumer court", "legal notice", "brakes fail"). Words with an everyday meaning are left to the model.

## Tried and dropped
- Few-shot examples from the dev set: token cost, and a risk of leaking answers into the score.
- A vector database: the tools are the source of truth.
- Code rules for reschedules and dropped slots: they broke real reschedules.

## Where it still fails
- Borderline judgements vary between runs (frustrated or neutral mood, reschedule or booking).
- There are few escalation examples, so escalation recall is loosely bounded.
- A mislabelled intent loses the booking. This fails closed against injection.
- The demo's trace API has no login. It holds synthetic data only; real data would need authentication and redaction.
