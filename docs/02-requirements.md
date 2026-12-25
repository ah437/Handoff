# 2. Requirements

Priority uses MoSCoW: M = must, S = should, C = could. Each requirement links to the test that checks it.

## Functional

| ID | Requirement | From | Priority | Checked by |
|---|---|---|---|---|
| F1 | Start a handoff when an opportunity becomes Closed Won | Marcus | M | `test_happy_path` |
| F2 | Read account, contact and opportunity from the CRM instead of trusting the webhook body | Elise | M | `test_happy_path` |
| F3 | Stop and explain in plain words when required fields are missing, then continue once fixed | Tom | M | `test_missing_data_then_fixed` |
| F4 | Look for an existing billing customer before creating one | Priya | M | `test_exact_match_links` |
| F5 | Send uncertain matches to a person, showing both records | Priya | M | `test_review_link`, `test_review_create_new` |
| F6 | Create the customer in billing, in XML | Priya | M | `test_happy_path` |
| F7 | Create the service desk account and contact, and open an onboarding case | Tom | M | `test_happy_path` |
| F8 | Write the new IDs and status back to the CRM | Marcus | M | `test_happy_path` |
| F9 | Update the CRM when the case moves forward | Marcus | S | `test_case_update_flows_back` |
| F10 | Find closed deals whose webhook never arrived | Elise | S | `test_reconcile_finds_missed_deal` |
| F11 | Let IT retry a failed handoff from the console | Elise | M | `test_outage_exhausts_then_manual_retry` |
| F12 | Invoice the customer automatically | Priya | Out of scope | |

## Non-functional

| ID | Requirement | Target | Checked by |
|---|---|---|---|
| N1 | Repeated webhooks have no extra effect | Zero duplicates | `test_duplicate_webhook_ignored` |
| N2 | A retry never repeats finished work | Zero duplicates, even when a reply is lost | `test_lost_reply_does_not_duplicate` |
| N3 | Temporary failures are retried with growing waits | 5 attempts | `test_outage_recovers` |
| N4 | Unsigned, altered or old webhooks are refused | 401 | `test_bad_signature_rejected`, `test_old_signature_rejected` |
| N5 | OAuth tokens are renewed without failing the handoff | Automatic | `test_expired_token_is_refreshed` |
| N6 | The console needs a login and blocks cross-site form posts | 401 / 403 | `test_console_requires_login`, `test_cross_site_post_blocked` |
| N7 | Every step is recorded with what was sent and returned, without secrets | All steps | `test_happy_path`, `test_no_secrets_in_step_log` |
| N8 | Late case updates never overwrite newer ones | Newest wins | `test_out_of_order_case_update_ignored` |
| N9 | Two IT staff can run it | One service, one database | [Runbook](11-runbook.md) |

## Assumptions and open questions

- One billing customer per CRM account. Brightwater has some parent and child accounts; handling them is a later phase.
- Case statuses are New, Open, Awaiting Info and Resolved. Tom's team would confirm these.
- How long contact details may stay in the step log is still open. The runbook includes a clean-up query.
