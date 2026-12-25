# Support cases

Five problems a customer could really call about. Each one can be recreated, so you can try to solve it before reading the answer.

```
./start.sh live
python support/lab.py 1
```

| | The customer says | What it turns out to be |
|---|---|---|
| [1](case-1.md) | "The website form stopped working last night." | <details><summary>Show</summary>Their server's clock</details> |
| [2](case-2.md) | "Some requests never arrive." | <details><summary>Show</summary>Accents, encoded twice</details> |
| [3](case-3.md) | "The same job is on the calendar three times." | <details><summary>Show</summary>A new ID on every retry</details> |
| [4](case-4.md) | "She has a plan, but it says she doesn't." | <details><summary>Show</summary>Not a bug: the contract ended</details> |
| [5](case-5.md) | "Your total is wrong." | <details><summary>Show</summary>Two answers explain the difference</details> |

## How I work through one

1. Read the message again and separate what they saw from what they think caused it.
2. Find the exact call or record. "It doesn't work" isn't something you can check, but call 13 is.
3. Ask what's different between one that worked and one that didn't.
4. Recreate it before saying what it is.
5. Reply with what happened, what to do, and who does it. Leave the theory out.
6. Ask what would have stopped the ticket from being needed.

To run the SQL in these notes: `docker compose exec db psql -U odoo handoff`
