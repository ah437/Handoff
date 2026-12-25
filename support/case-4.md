# Case 4: "She has a plan, but it says she doesn't"

> Garrison Foods got a message saying they have no service plan. They've been with us for years!
> Dana

## What I checked

First, what the request says:

```sql
SELECT r.name, p.name AS customer, r.state, r.note FROM service_request r JOIN res_partner p ON p.id = r.partner_id ORDER BY r.id DESC LIMIT 1;
```
```
   name   |       customer       | state |                note
----------+----------------------+-------+------------------------------------
 SR-00015 | Garrison Foods Corp. | quote | Contract SC-5103 ended 2026-11-13.
```

Then the contract, in case the date was moved wrong:

```sql
SELECT c.name, c.state, c.date_start, c.date_end, c.value FROM service_contract c JOIN res_partner p ON p.id = c.partner_id WHERE p.ref = 'C-1393';
```
```
  name   | state | date_start |  date_end  |  value
---------+-------+------------+------------+---------
 SC-5103 | ended | 2025-11-14 | 2026-11-13 | 8890.00
```

And the original spreadsheet, because that's what Dana trusts:

```
SC-5103,Premium,C-1393,"8 890,00 $",11/14/2025,11/13/2026,4,Active
```

The dates match. The spreadsheet says "Active", but its own end date has passed.

## Cause

The system is right. The contract ended on November 13 and nobody renewed it. It's one of the 17 from the first report.

## What I'd send

> Hi Dana,
>
> You're right that they've been with you for a while, but their contract ran out on November 13. The spreadsheet still said "Active", which is why it was easy to miss. It's one of the 17 we listed in the proposal.
>
> Their freezer isn't holding temperature, so I'd call them today. If you want to honour the plan, renew SC-5103 in Odoo and book the visit from there. It's worth $8,890 a year, so it may be a good time to talk about renewing.
>
> Do you want to go through the rest of the list together this week?

## So it doesn't happen again

This is where support and customer success meet. Closing it as "working as intended" would be correct and wouldn't help anyone. The real fix is a weekly look at contracts that are ending, which is one of the goals in the [first month](../deal/5-first-month.md).
