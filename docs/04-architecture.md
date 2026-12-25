# 4. Architecture

![How the systems connect](images/architecture.svg)

## Parts

| Part | Job |
|---|---|
| Webhook receiver | Checks the signature, stores the event, answers in milliseconds |
| Worker | Carries out the steps one at a time and records each one |
| PostgreSQL | Holds the queue, the step log, the ID links and review decisions |
| Console | Discovery, proof of concept, launch checks, customers, duplicates, support, health and settings. Each role sees only its own pages. |
| Sign-in | OpenID Connect with PKCE. Groups from the identity provider become roles through `config/roles.json`. |
| Activity log | Who did what. It is both the audit trail and the source for adoption figures. |
| Connectors | One each for the CRM (REST/JSON, OAuth), service desk (REST/JSON, OAuth) and billing (XML, API key) |
| Sandbox | Stand-ins for the three systems, used for local runs and tests |

## A normal handoff

```mermaid
sequenceDiagram
  participant CRM
  participant Hub
  participant Billing
  participant Desk as Service desk
  CRM->>Hub: Signed webhook (opportunity closed)
  Hub-->>CRM: 202 Accepted
  Hub->>CRM: OAuth token, then read account, contact, opportunity
  Hub->>Billing: Search for an existing customer
  Hub->>Billing: Create customer (XML)
  Hub->>Desk: Create account and contact, open case
  Hub->>CRM: Write back IDs and status
  Desk->>Hub: Signed webhook (case moved)
  Hub->>CRM: Update onboarding status
```

## When something goes wrong

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running
  running --> completed
  running --> waiting_retry: system down or busy
  waiting_retry --> running: wait is over
  waiting_retry --> failed: five attempts used
  running --> needs_data: required field missing
  needs_data --> queued: person fixes it and rechecks
  running --> needs_review: possible duplicate
  needs_review --> queued: person decides
  running --> failed: request rejected
  failed --> queued: person retries
  completed --> [*]
```

## Data flow and ownership

| Data | Owner | Direction |
|---|---|---|
| Company, address, contact | CRM | CRM to billing and service desk |
| Contract value and dates | CRM | CRM to the onboarding case |
| Billing customer number | Billing | Billing to CRM |
| Case number and status | Service desk | Service desk to CRM |

## Decisions and trade-offs

**D1. A small custom hub instead of Zapier or Make.** Those tools would get the simple path working in an afternoon. They are weaker at "pause until a person decides, then continue" and at showing exactly what was sent. The cost is that someone must run the hub. If Brightwater had no IT staff, I would recommend the no-code option with a simpler scope.

**D2. PostgreSQL as the queue.** At 45 to 100 handoffs a month, a message broker adds something else to monitor and no benefit. `FOR UPDATE SKIP LOCKED` gives safe claiming. I would revisit this in the thousands per hour.

**D3. The webhook is a signal, not the data.** The hub reads the record again from the CRM. That is one extra call, but late or replayed webhooks can't write old details.

**D4. Matching rules that can be explained.** The score uses name, postal code and phone or email domain, with thresholds in `config/rules.json`. A trained model might catch more, but Priya needs to know why a record was flagged.

**D5. Uncertain matches stop the handoff.** This slows some customers down. Merging two billing customers after invoices go out costs far more.

**D6. Safe to repeat instead of all-or-nothing.** Three separate systems can't share a transaction. Each create carries the CRM ID as a reference, and the hub looks for that reference before creating. A half-finished handoff resumes instead of being undone.

**D7. Sandboxes that copy real API shapes.** I built against local stand-ins so anyone can run the project without accounts. They follow the documented request shapes for the Salesforce REST API and ServiceNow Table API, but cover only the calls this project makes. Working here does not prove it works against a live org; see [connecting real accounts](13-connect-live-accounts.md).

**D8. Groups decide roles, not a user list in the hub.** The customer's IT team already adds and removes people in one place. The cost is that a group change only applies at the next sign-in, at most eight hours later.

**D9. The health score is a plain sum.** Five parts, with weights in `config/health.json`, and a reason beside each one. A customer success manager can explain it on a call. The weights are my judgement and have not been tested against customers who stayed or left.

**D10. AI only drafts, and only from redacted facts.** The optional reply helper gets the error, the step and the help article. It never gets names or contact details, and a person must save the reply. Without a key, or if the call fails, a template is used. I kept AI away from duplicate matching, because Priya needs a reason she can check.

**D11. The proof of concept runs in the product.** Each check creates its own test customer and causes a real outage or a lost reply. It refuses to run outside the sandbox, because it breaks things on purpose.

## Limits

- One worker. More would need a per-account lock.
- The step log contains contact details, so the database needs the same care as the CRM.
- One local admin login remains for scripts and for when single sign-on is down. Its password must be changed before go-live, and the launch page checks that.
- The local login has no lockout after repeated wrong passwords. Put the hub behind a proxy that limits attempts.
- One deployment serves one customer. Watching several customers side by side would need a customer ID on every table.
