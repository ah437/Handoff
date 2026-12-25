# 8. Testing

## Results

Run on 24 December 2026 on a local machine against the sandbox.

| Check | Result |
|---|---|
| Automated tests (`python -m pytest`) | 78 passed, 0 failed |
| Postman collection run with Newman | 19 requests, 30 checks, 0 failed |

The tests start the real hub and sandbox and talk to them over HTTP with a real PostgreSQL database. The AI helper was tested with a stand-in, not a live model. The tests do not cover live Salesforce or ServiceNow accounts, load, or browsers other than Chromium.

## What is covered

| Area | Examples |
|---|---|
| Normal flow | Records created in all three systems with the right links between them |
| Duplicates | Clear match, uncertain match (both choices), similar name that is a different company |
| Bad data | Missing contact email, broken webhook body, deal that is not really closed |
| Failures | System down then back, down too long, reply lost after the work was done, token expired |
| Order and repeats | Same webhook twice, older case update arriving late, webhook never sent |
| Access | No login, wrong login, forged signature, old signature, form post from another site, secrets kept out of logs |
| Single sign-on | Every step of the flow, reused links, a wrong PKCE verifier, a person with no group, seven role checks |
| Pre-sales | Six recommendations including "don't do this", and the business case checked by hand |
| Launch | A missing CRM field, a locked field, a messy customer file, a risky rule change |
| Support | Failure to ticket to bug report to close, with customer details kept out |
| Success | The health score checked by hand, looking back in time, and advice that points at one cause |

## Problems testing turned up

1. **A webhook sent too early blocked the real one.** If a webhook arrived before the deal was closed, the hub parked it and then treated the later, valid webhook as a repeat. A waiting handoff is now checked again when a new webhook arrives. Covered by `test_wrong_stage_is_not_processed`.
2. **I expected the wrong answer from the matching rules.** I first wrote a test saying two companies that share one word and a postal code should go to review. Looking at the pair, they are clearly different businesses, so creating a new customer is right. I changed the test, not the rules.
3. **Times were labelled UTC but weren't.** Looking at a real ticket showed its deadline in local time with "UTC" beside it. The database connection is now fixed to UTC.
4. **The demo contradicted itself.** The health page said billing was active while the caption said it had gone quiet, because my own demo clicks counted as use. The recording script now removes them.
5. **A good total hid a problem.** The score read "Healthy" while customers had waited six days. Any part below half now caps the status at "Watch".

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
| 7 | Sign in as Priya, then as Tom. Look for the duplicate buttons | Priya can decide. Tom sees "Waiting for billing to decide" | | |
| 8 | Open a ticket from a failed customer | The facts are attached and a help article is suggested | | |

After each script, ask: "Was anything on the screen unclear?"
