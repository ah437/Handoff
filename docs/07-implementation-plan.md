# 7. Implementation plan

A plan for a six-week rollout at the fictional customer. Dates and effort are estimates.

| Week | Work | Owner | Finished when |
|---|---|---|---|
| 1 | Confirm requirements, field mapping and matching rules | Solutions engineer, Priya, Marcus | Priya and Marcus agree in writing |
| 2 | Create limited API accounts in test systems; add CRM fields | Elise | The hub can log in to all three |
| 3 | Connect the hub to test systems; adjust mapping | Solutions engineer | One deal goes through end to end |
| 4 | Score past customer pairs; tune matching. Failure drills. | Solutions engineer, Priya | Priya accepts the results |
| 5 | User acceptance testing; training | All leads | Every UAT script is signed |
| 6 | Go live for one sales team, then everyone | Dana decides | Five working days without a failure left open |

## Go-live checklist

The **Launch** page tracks the parts that can be checked or signed there, and lists what still blocks go-live.

- [ ] All UAT scripts signed
- [ ] Connection checks pass on the Launch page
- [ ] The current customer list has been checked for duplicates and missing details
- [ ] Production secrets are set outside the code, and test secrets are no longer valid
- [ ] API accounts have only the access listed in [doc 13](13-connect-live-accounts.md)
- [ ] Database backup restored once as a test
- [ ] Billing and IT each know who watches the console, and when
- [ ] Manual process still available for two weeks

## Rolling back

Turn off the CRM webhook. New deals go back to the email process. Records already created stay where they are, because they are valid. When the webhook is back on, run the missed-deal check. It will also pick up deals handled by hand in the meantime, so let billing link those from the review screen.

## Risks

| Risk | Likelihood | Response |
|---|---|---|
| Sales skips required fields | High at first | The account shows exactly what is missing; Marcus gets a weekly count |
| Too many records sent for review | Medium | Tune the cut-offs in week 4 |
| Billing is down for a long time | Medium | Automatic retries, then a retry button |
| One person knows the hub | Medium | Runbook, and Elise runs the week 4 drills herself |
| Parent and child accounts | Medium | Out of scope for now; reviewers create a new customer and add a note |
