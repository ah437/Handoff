# 1. Discovery

> Brightwater Mechanical is a fictional company. The people, quotes and numbers here were written for this project. No real customer was interviewed.

**Customer:** Brightwater Mechanical, a commercial heating and refrigeration service company with about 240 staff in Ontario and New York State. It signs roughly 45 new service contracts a month.

## The problem in one paragraph

When a salesperson closes a deal, nobody else's system knows. Sales emails a spreadsheet to billing. Billing retypes the customer into an older billing system. Someone then emails the service desk, who retype it again and open an onboarding case. Customers wait about three and a half business days before anyone calls them, and some are set up twice under slightly different names.

## Discovery meeting notes

| | |
|---|---|
| Length | 60 minutes |
| Attendees | Dana Okafor (VP Operations), Marcus Bell (Sales Operations Lead), Priya Raman (Billing Manager), Tom Lindqvist (Service Desk Manager), Elise Caron (IT Administrator) |
| Goal | Understand how a signed deal becomes an active service customer |

**What each person said**

- **Marcus:** Sales marks the deal Closed Won, exports the account and emails billing. If he is on vacation, it waits.
- **Priya:** Her team retypes every customer. The billing system has an API, but it only speaks XML and nobody has used it. Duplicates are her biggest headache: "Harbour Foods Ltd" and "Harbor Foods Limited" were billed separately for four months.
- **Tom:** His team often learns about a customer when that customer calls to complain. Cases get opened without a site contact.
- **Elise:** There are two people in IT. She won't support anything she can't restart and read logs for. She is not allowed to give an outside tool an admin login.
- **Dana:** She wants customers contacted within one business day and will judge the project on that.

**What was underneath the first request.** The opening ask was "can you sync our CRM to billing?" A plain sync would have copied the duplicates faster. The real need is a controlled handoff: check the record, look for an existing customer, ask a person when unsure, and tell sales what happened.

## Stakeholders

| Person | Cares about | Influence | How to work with them |
|---|---|---|---|
| Dana, VP Operations | First contact within one day | Decides | Weekly one-page status; owns go or no-go |
| Priya, Billing | No duplicates, no bad invoices | Can block | Agrees the matching rules; tests the review screen |
| Tom, Service Desk | Complete cases with a contact | High | Agrees the case template and statuses |
| Marcus, Sales Ops | No extra typing for sales | High | Agrees which CRM fields are required |
| Elise, IT | Security and support load | Can block | Reviews access; owns the runbook after go-live |

## Technical discovery questionnaire

| Question | Answer | Why it matters |
|---|---|---|
| Which system is the source of truth for customer details? | CRM | Data flows out of the CRM; only status flows back |
| What event starts the handoff? | Opportunity stage becomes Closed Won | Event-driven start, no polling delay |
| Can the CRM send webhooks and issue OAuth tokens? | Yes to both | No shared passwords |
| What does the billing API accept? | XML over HTTP with an API key | Needs a translation layer |
| Can billing reject a repeated request safely? | Yes, on an external reference | Makes retries safe |
| How often is each system down? | Billing restarts most nights and at times mid-day | Retries are required, not optional |
| What makes two customers "the same"? | Usually name and postal code; phone helps | Basis for matching rules |
| Who may see customer contact details? | Billing, service desk and IT | Console needs a login |
| What happens today when a step fails? | Someone notices days later | Failures must be visible and restartable |
| Volume now, and in two years? | 45 a month, maybe 100 | A single worker is plenty; no message broker needed |

## Agreed success measures

1. A closed deal reaches billing and the service desk without retyping.
2. No customer is created twice without a person approving it.
3. When a system is down, the handoff finishes by itself after it recovers.
4. Any failure is visible with a reason a non-developer can read.
