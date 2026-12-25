# 12. Business value

Brightwater is fictional, so there are no real savings to report. This page keeps **what I measured** apart from **what I assumed**.

## Measured, on my machine against the sandbox

| Measure | Result |
|---|---|
| Closed deal to records in all three systems | Median 0.41 seconds, slowest 0.43 seconds, over 50 runs |
| Duplicates created when a reply is lost | 0 in the automated test |
| Manual steps in a clean handoff | 0 between closing the deal and the case opening |

Real systems on a real network will be slower. The timing shows the hub adds very little delay of its own. It does not predict production speed.

## Assumed

These are the inputs in `config/business_case.json`. At a real customer, each one would come from discovery and be checked by its owner.

- 45 contracts a month, 65 minutes of handling each
- 12% need rework, at 90 minutes each
- Staff time costs $42 an hour; build work costs $95 an hour

## Estimated result (CAD)

Today: 540 contracts a year, 682 staff hours, $28,652.

| | Cautious | Expected | Optimistic |
|---|--:|--:|--:|
| Hours saved a year | 392 | 542 | 612 |
| Staff time value | $16,481 | $22,756 | $25,704 |
| Running cost a year | $5,200 | $4,200 | $3,600 |
| Net benefit a year | $11,281 | $18,556 | $22,104 |
| Build cost | $24,700 | $19,000 | $15,200 |
| Payback | 26 months | 12 months | 8 months |
| Three-year return | +37% | +193% | +336% |

The expected case leaves 12 minutes per contract for reviews and corrections, because people still handle those.

## How to read this

- **The money case is modest.** At 45 contracts a month, the cautious case takes over two years to pay back. I would say that to the customer.
- **The stronger reasons are harder to price:** customers called sooner, and no double billing. I left them out of the table instead of inventing a figure.
- **Volume matters most.** Run `python tools/roi.py` with 100 contracts a month to see the difference.
- Saved hours become cash only if the team uses the time for something else or avoids a hire.

## What I would measure after go-live

The **Success** page already records the number of customers set up, duplicates stopped, setup time and who uses it. These still need someone to collect them:

| Measure | How |
|---|---|
| Time from closed deal to first call | CRM close time against the case's first activity |
| Duplicates found per month | Billing's monthly check |
| Handoffs needing a person | Count of reviews and Needs data |
| Handling minutes per contract | A one-week sample before and after |
