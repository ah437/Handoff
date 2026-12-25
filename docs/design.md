# How it's designed, and why

```mermaid
flowchart LR
    F[Customer's files] --> E[Engine<br/>plain Python]
    A[Customer's answers] --> E
    E -->|questions| P[Customer page]
    P --> A
    E -->|clean records| R[Rehearse<br/>load, check, rewind]
    R -->|result to approve| P
    P -->|approval| G[Go live<br/>same load, kept]
    G --> O[(Customers, equipment,<br/>contracts, visits)]
```

## The plan is worked out again every time

The engine takes the files, the column choices and the answers, and returns clean records plus whatever questions are left. It never edits data step by step. The same input always gives the same result, so a newer file doesn't need special treatment. Run it again and only new problems get asked.

This works because a question is identified by what it's about, not by its row. "Who is C-1582?" is still answered after the rows move. If two rows disagree in a new way, the old answer doesn't apply and it asks again.

**The cost:** all the files are read again on every check. That's fine for tens of thousands of rows. Millions would need a staging table.

## A rehearsal is a real load

I first thought about checking the records without loading them. That misses the rules that live in Odoo and in the database, like a serial number that's already taken. So the rehearsal really creates everything inside a savepoint, reads it back, and rolls back.

If the batch fails, it retries one record at a time. That's slower, but it lists every bad record instead of only the first.

**The cost:** a rehearsal holds a transaction open while it runs. Other apps installed in Odoo could also do things a rollback can't take back, like sending an email. The apps here don't.

## Approval is tied to the exact data

Every plan has a fingerprint made from the records it would load. The rehearsal and the approval each store it. Go-live works only when all three match, so nobody can approve one thing and get another.

These fields are also protected on the server. A read-only field on an Odoo form can still be changed through the API, so `write` and `create` refuse them.

## Newer files after go-live

By then there are three versions of a value: what was loaded, what the new file says, and what's in Odoo now.

| The file changed | Someone edited it in Odoo | Result |
|---|---|---|
| Yes | No | Update it |
| No | Yes | Leave it |
| Yes | Yes | Keep the edit in Odoo and report it |

Records that disappear from the file are reported, never deleted. Records someone deleted in Odoo aren't brought back.

## Undo has limits

Undo removes what was moved. It refuses if a moved value has been edited, a visit has been done, something new depends on a record, or the customer has accepted. After that, fixing forward is safer. Equipment categories it created are kept, because other records may use them.

## The proof of concept runs inside the rehearsal

The customer's seven tests need their data to be loaded, and a rehearsal already does that. So the tests run just before the rewind. One of them books a real service request, checks where it went, and then it's gone with everything else.

**The cost:** the website test skips the network and the signature. Those have their own tests, plus the Postman collection.

## The API is one call, not a sync

The website sends a request and gets the answer right away. I didn't add a queue, because a person is waiting on the other side and needs to know if it worked.

- **Retries:** the database only allows one request per ID. When I sent eight copies at the same moment, one was booked and the other seven got the same answer back.
- **Refused calls are logged too.** Those are the ones people ask about. Every call is kept for 30 days and then deleted, because it can hold names and phone numbers.
- **What's Wrong** reads that log and looks for patterns. For example, if only messages with accents fail, the key must be right and the encoding is wrong.

**The cost:** if Odoo is down, the website has to tell the visitor to call instead. For a small company with a phone, I think that's the right trade.

## The browser demo uses the same engine

The engine has no Odoo in it, so it can run in a browser through Pyodide (Python compiled to WebAssembly). It's the same code, not a copy, so the demo and the product can't disagree. The visitor's files never leave their computer.

## Who can do what

| | Consultant | Lead | Customer, by link |
|---|---|---|---|
| Add files, choose columns, rehearse | Yes | Yes | Can send a newer file before go-live |
| Answer questions | Yes, under their own name | Yes | Yes |
| Approve and accept | No | No | Yes |
| Go live, undo | No | Yes | No |

The link is the weak spot. Consultants can open it too, so the approval shows which name was typed, not who typed it.
