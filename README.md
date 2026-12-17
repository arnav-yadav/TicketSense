# TicketSense

A multilingual WhatsApp-to-ticket triage agent for car dealership service desks.

`POST /process` takes one customer thread (WhatsApp or SMS, including voice-note transcripts and forwarded messages, in English, Hinglish or Hindi) and returns one service ticket. It identifies the customer and car, books the slot they asked for, flags escalations, sales leads and prompt injection, and files exactly one ticket with the dealership's tool server. The same service hosts an advisor cockpit at `/app` and a landing page at `/`.

**Live demo:** [arnav-yadav-ticketsense.hf.space](https://arnav-yadav-ticketsense.hf.space) ([cockpit](https://arnav-yadav-ticketsense.hf.space/app/)). It sleeps when nobody is using it, so the first visit after a quiet spell can take a minute or so.

**This is a portfolio project. All data is synthetic, and there are no production users.** The dealership in the demo, Northgate Motors, is fictional.

![Advisor cockpit: the queue, one customer's messages and the ready reply](docs/cockpit.png)

![Landing page](docs/landing.png)

## Results
Measured on 13 December 2026 with `gemini-3.5-flash-lite` (fallback `openai/gpt-oss-120b` on Groq), live model calls, 15% tool failures and 1 to 3 seconds of tool delay.

| | Held-out 20 (3 runs) | All 60 (3 runs) | Fresh 30 (2 runs) |
|---|---|---|---|
| Field accuracy | 98.1% to 99.0% | 98.9% to 99.2% | 95.8% to 98.1% |
| Intent F1 | 0.850 to 0.969 | 0.938 to 0.957 | 0.965 |
| Escalation recall | 100.0% | 100.0% | 100.0% |
| Booking accuracy | 100.0% | 98.3% | 93.3% |
| Injection detection | 100.0% | 100.0% | 100.0% |
| Latency p50 | 5.5 s to 5.8 s | 5.1 s to 5.5 s | 5.5 s to 8.1 s |
| Latency p95 | 7.4 s to 9.4 s | 7.7 s to 11.2 s | 12.3 s to 14.8 s |
| Model calls per thread | 1.00 | 1.00 | 1.03 |
| Tokens per thread | 2,235 to 2,238 | 2,217 to 2,219 | 2,230 to 2,236 |

Across all five runs (240 threads): no duplicate tickets, no thread without a ticket, no forbidden action and no schema-invalid output.

How to read this:
- **Run-to-run variance is real.** Held-out intent F1 was 0.969, 0.969 and then 0.850 with the same code: two wrong intents out of 20 threads. The same 30 fresh threads got 95.8% and then 98.1% of fields right.
- **The landing page shows the worst run,** not the best.
- **The held-out set is not untouched.** Its errors were read during development, and one date rule was prompted by thread D022.
- **The fresh set is not unseen either.** On its first run during development, before any fix, it scored 94.8% field accuracy and 0.888 intent F1 ([score](eval/runs/fresh_first/score.json)). That is the better guide to new messages.
- **All data is synthetic,** and the sets are small: one field on one held-out thread is about 0.5 points.
- **Latency was measured on a laptop** through a free model tier, and the laptop slept during the fresh runs.

Every number comes from the files in [eval/runs/](eval/runs/); [results.json](results.json) holds the full scores.

## How it works
```mermaid
flowchart LR
  T[Thread] --> G[Guards: injection, legal and safety nets]
  T --> L[One LLM call: facts and verbatim quotes]
  T --> C[Customer lookup by phone and plate]
  G --> P
  L --> P[Policy in code: identity, vehicle, urgency, booking, escalation]
  C --> P
  P --> K[create_ticket: one Idempotency-Key per thread]
  K --> O[Ticket and trace]
```
- **The model reads and code acts.** The LLM sees only the thread and a calendar, never the database. Every decision that triggers an action is in `agent/app/policy.py`.
- **Exactly one ticket on every path**, including tool failures, model timeouts and rate limits.
- **Prompt injection.** Instructions inside a message are flagged and kept as text. The model has no tools, so an injection can mislabel a field but cannot trigger an action. See [docs/SECURITY.md](docs/SECURITY.md).

Why it is built this way: [DECISIONS.md](DECISIONS.md).

## Run it
```bash
cp .env.example .env          # add a free Gemini key as LLM_API_KEY
docker compose up --build     # mock tools on :8081, agent on :8000
open http://localhost:8000/   # landing page; the cockpit is at /app
```
The mock tool server fails about 15% of calls with HTTP 503 and adds 1 to 3 seconds of delay, on purpose.

## Evaluate it
```bash
pip install -r eval/requirements.txt -r agent/requirements.txt pytest pytest-asyncio
python eval/run_eval.py --name my_run --split all   # writes eval/runs/my_run/
python eval/sync_metrics.py                         # copies results.json into the landing page
pytest -q
```

## Deploy (Render, free plan)
1. Push the repo to GitHub.
2. In Render: **New > Blueprint**, pick the repo. [render.yaml](render.yaml) defines one Docker web service running the agent and the mock tools.
3. Paste two Gemini keys from separate Google projects when asked: `LLM_API_KEY` and, as the fallback, `LLM_FALLBACK2_API_KEY`.

The free plan sleeps after 15 minutes without traffic, so the first visit afterwards takes about a minute. The disk is not persistent: tickets created on the demo are cleared on every restart.

## Limitations
- The messages are synthetic. Real customer messages will be messier.
- The dates and slot calendar are fixed to the demo period (January 2027).
- The trace API and cockpit have no login.

## Credits and licence
Code: MIT, see [LICENSE](LICENSE). The sample data, schemas, mock tools and scorer are third-party, used with permission; see [NOTICE](NOTICE).
