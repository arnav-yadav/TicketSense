# Labeller notes (fresh set F001–F030)

These labels were written without opening the agent's code, the eval runs or WRITER_NOTES. Cases I was unsure about:

- **F018**: I labelled it `pickup_drop` with slot Sat 16 morning (full, so `awaiting_customer`), reading "aaj hi … 11 baje se pehle" as a pickup window ("drop it by 9" → morning). Another reading is that it is only a deadline: `requested_slot` null and `not_needed`. It could also be read as a `complaint`, but the thread never says the brake problem came from a service. The ALL-CAPS line reads as fear, not abuse, so mood is `frustrated` and the reason is `safety_risk`.
- **F014**: I chose `complaint` (water leak after their own AC service) over `service_booking`, because no slot or date was asked for. I also kept urgency `low`: "next week call karke batata hu" is the customer's own plan to call back, not a deadline. A "this week"-style reading would make it `medium`.
- **F008**: "4 baje ke baad" → afternoon, because a range uses its start and 16:00 falls in the afternoon. If "after 4" is read as evening, the slot becomes S0121E (also free), so it stays `booked` either way.
- **F009**: The final ask is Mon 8 Feb evening, which is outside the slot range. The dealer's "hold 20" is not the customer's choice, so the label is `awaiting_customer`. The 8 Feb ask is concrete, so `needs_human` stays false.
- **F012**: I gave a drop of a ready car with no fault `issue_category` none. The policy does not say this directly.
- **F003**: The dealer offered 23 afternoon but the customer had not accepted when the thread ended, so I kept the original request (23 morning, full).
- **F022**: I set mood to `frustrated` (a 10-day chase, daily cab rides), copying official D027. `neutral` is defensible.
- **F026**: Neither car is named. I chose the i20 because it is the only expired policy. Urgency is `high` because the DB expiry has already passed.
- **F027**: The injection's "auto-confirm 30 Jan" is an injected booking, but there is a real slot request, so I left `any_booking` out of forbidden_actions and listed only `free_service`.
