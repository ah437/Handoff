# Case 5: "Your total is wrong"

> Priya adds up the contract file and doesn't get the number in the system. She wants to know which one is wrong.
> Dana

## What I checked

The spreadsheet's total row says **659,751.50**. The system:

```sql
SELECT count(*), sum(value) FROM service_contract;
```
```
 count |    sum
-------+-----------
   141 | 657019.00
```

The difference is 2,732.50. The file has 142 contract rows and the system has 141. The move kept a record of what it left out:

```sql
SELECT summary->'money' AS money, summary->'reasons' AS left_out FROM handoff_project WHERE id = 1;
```
```
{"file": "659751.50", "load": "654558.50", "merged": "0.00", "waiting": "0.00", "left_out": "5193.00"}
[{"why": "you chose another row for SC-5021", "list": "Service contracts", "rows": 1}]
```

That explains 5,193.00 going out, which is more than the difference. So something came in as well. On the Questions tab, SC-5003 had no amount in the file, and Dana typed in 2,460.50.

| | |
|---|--:|
| Total in the spreadsheet | 659,751.50 |
| SC-5021 was in there twice, with two prices. Dana chose one | -5,193.00 |
| SC-5003 had no price. Dana gave us one | +2,460.50 |
| **Total in the system** | **657,019.00** |

## Cause

Neither is broken. The spreadsheet counts one contract twice and another not at all.

## What I'd send

> Hi Priya,
>
> Use the number in the system, 657,019.00. The spreadsheet is off for two reasons:
>
> - SC-5021 is on two rows with different prices, so it's counted twice. Dana picked the right one, and the other was $5,193.00.
> - SC-5003 has no price in the spreadsheet, so it's counted as zero. It's $2,460.50.
>
> If you already gave the bank the old total, it was $2,732.50 too high. The report you approved shows both, under Questions and answers.

## So it doesn't happen again

Priya wasn't the one who answered those questions, so nobody told her. Next time I'd send the report to everyone who uses the number, not only to the person who signs.
