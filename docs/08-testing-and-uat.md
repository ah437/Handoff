# 8. Testing

## Results

Run on 24 December 2026 on a local machine against the sandbox.

| Check | Result |
|---|---|
| Automated tests (`python -m pytest`) | 32 passed, 0 failed |
| Postman collection run with Newman | 19 requests, 30 checks, 0 failed |

The tests start the real hub and sandbox and talk to them over HTTP with a real PostgreSQL database. They do not cover live Salesforce or ServiceNow accounts, load, or browsers other than Chromium.

## What is covered

| Area | Examples |
|---|---|
| Normal flow | Records created in all three systems with the right links between them |
| Duplicates | Clear match, uncertain match (both choices), similar name that is a different company |
| Bad data | Missing contact email, broken webhook body, deal that is not really closed |
| Failures | System down then back, down too long, reply lost after the work was done, token expired |
| Order and repeats | Same webhook twice, older case update arriving late, webhook never sent |
| Access | No login, wrong login, forged signature, old signature, form post from another site, secrets kept out of logs |

## Two problems testing turned up

1. **A webhook sent too early blocked the real one.** If a webhook arrived before the deal was closed, the hub parked it and then treated the later, valid webhook as a repeat. A waiting handoff is now checked again when a new webhook arrives. Covered by `test_wrong_stage_is_not_processed`.
2. **I expected the wrong answer from the matching rules.** I first wrote a test saying two companies that share one word and a postal code should go to review. Looking at the pair, they are clearly different businesses, so creating a new customer is right. I changed the test, not the rules.

## User acceptance scripts

These are ready for someone else to run. **No outside user has signed them off yet.**

| # | Do this | You should see | Pass? | Name and date |
|--:|---|---|---|---|
| 1 | Close the Cedar Point deal | Done, with a new billing number and case | | |
| 2 | Close the Harbor Foods deal, compare the records, choose "Same company" | Linked to BC-2201, no new billing customer | | |
| 3 | Close the Tamarack deal | Needs data, saying the contact email is missing | | |
| 4 | Add the email in the sandbox, then choose "Check again" | Done | | |
| 5 | Take billing down for 3 calls, then close the Granite Ridge deal | Retrying, then Done without help | | |
| 6 | Start the Cedar Point case | CRM status changes to In progress | | |

After each script, ask: "Was anything on the screen unclear?"
