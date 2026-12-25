# 11. Support runbook

For IT. Start with the customer's page in the console. The last step shows what was sent and what came back.

## Common problems

| What you see | Likely cause | What to do |
|---|---|---|
| Retrying: "is unavailable (HTTP 503)" | The other system is restarting | Wait. After 5 tries it becomes Failed; choose **Retry now** once the system is back. |
| Failed: "refused our login" | Client ID or secret changed | Update the setting, restart the hub, choose **Retry now** |
| Failed: "rejected the request (HTTP 400)", naming a column | A CRM field was renamed or removed | Restore the field, or change `hub/workflow.py` |
| Failed: "rejected the request (HTTP 422)" from Billing | A value billing won't accept | Open the step and compare with the [field mapping](06-field-mapping.md) |
| A closed deal is not in the console | The webhook never arrived, or got a 401 | Run the missed-deal check below. If you see 401s, compare the shared secret and the server clock. |
| Everything stays on Queued | The worker stopped | Restart the hub. Interrupted handoffs continue safely. |

## Commands

```bash
curl http://127.0.0.1:8000/health
curl -X POST -u admin http://127.0.0.1:8000/api/reconcile       # missed-deal check; asks for the password
```

```sql
-- What needs attention?
SELECT id, account_name, status, message FROM runs WHERE status IN ('failed','needs_data','needs_review') ORDER BY id;
-- Which system fails most?
SELECT summary, count(*) FROM steps WHERE status = 'error' GROUP BY summary ORDER BY 2 DESC;
-- Remove contact details from finished handoffs after 90 days (the 90 is a placeholder; agree it with the business)
UPDATE steps SET calls = '[]' WHERE created_at < now() - interval '90 days';
UPDATE runs SET context = context - 'account' - 'contact' WHERE status = 'completed' AND finished_at < now() - interval '90 days';
```

## Practice drills

1. **Outage.** In the sandbox, take billing down for 3 calls and close a deal. It should retry and finish.
2. **Lost reply.** Choose "Lose the next billing reply" and close a deal. Billing saves the customer but the hub never hears back. Check that billing still has only one record.
3. **Wrong secret.** Start the hub with a wrong `CRM_CLIENT_SECRET`. Read the message, fix the setting and retry.

## Example: a customer that looked stuck

**Reported:** "Tamarack Hotels closed this morning and has no case."

1. The console shows Needs data: "Site contact email" is missing.
2. The step shows the contact came back from the CRM with an empty email, so the hub is working and the record is incomplete.
3. Sales adds the email. Choosing **Check again** finishes the handoff.
4. If this keeps happening, make the email required in the CRM at the closing stage. That fixes the cause.
