# 2. Requirements and solution

## What they need

Each one came from a person on the call. The last column is how I'd prove it to them.

| # | Need | Who | Priority | Fit | Proof |
|---|---|---|---|---|---|
| 1 | Nothing from the spreadsheets gets lost | Dana | Must | Included | Count every row |
| 2 | The contract total matches the books | Priya | Must | Included | Add up both sides separately |
| 3 | Every active contract has its next visit booked | Marcus | Must | Included | Check each contract |
| 4 | See which contracts are about to end | Dana | Must | Included | Compare the list with the file |
| 5 | Website requests go straight to dispatch | Marcus | Must | Included, with setup | Send one |
| 6 | Old customer numbers keep working | Priya | Should | Included | Look up each merged number |
| 7 | Down for less than an hour | Marcus | Must | Included | Time it |
| 8 | Invoices reach QuickBooks | Priya | Should | Extra work | Not part of this |
| 9 | Technicians can work without signal | Marcus | Later | Not possible | Not part of this |

These live in Odoo too, on the **Requirements** tab. Numbers 1 to 7 are tested there against the customer's real data.

## How it fits together

```mermaid
flowchart LR
    W[Brightwater's website] -->|signed request| A[Service requests API]
    X[Three spreadsheets] --> H[Handoff<br/>questions, rehearsal, go-live]
    subgraph Odoo
        A --> R[Requests and visits]
        H --> R2[Customers, equipment,<br/>contracts]
        R --- R2
        A --> L[Call log and diagnosis]
    end
    Dana --> H
    Marcus --> R
    Priya --> R2
```

## Options for the website

| Option | Good | Bad |
|---|---|---|
| Keep email and have Odoo read it | Nothing changes on their site | Free text, so someone still has to match the customer |
| Put an Odoo form on their site | No code for them | Looks different from their site, and they lose control of it |
| **Their form calls our API** | The customer is matched right away, and they keep their page | Their web person has to add about 30 lines |

I'd recommend the API. Marcus's problem is matching and retyping, and only the API removes that. If their web company can't do it in time, email is the way to start, and nothing else in the plan has to wait.

## Security questions they might send

| Question | Answer |
|---|---|
| How does the website prove who it is? | Every request is signed with a shared key (HMAC-SHA256). The key itself is never sent. |
| Can someone replay a request they captured? | Only for five minutes, and it would return the first answer instead of booking again. |
| What if the key leaks? | Replace it in Odoo. The old key works for 24 more hours so you can switch. To cut it off right away, pause the connection. |
| Who can see the key? | Only Odoo administrators. |
| What do you log, and for how long? | Each API call with its content, for 30 days. Then it's deleted. |
| Who can move the data in? | Only a lead, and only after you've approved a rehearsal of that exact data. |
| Do you have SOC 2 or a penetration test? | No. This is a student project. |
| Is there single sign-on? | Odoo supports it. I haven't set it up or tested it here. |
| Is the customer page safe? | It's a private link with no password, so anyone who has it can answer and approve. Before real use I'd add a sign-in. |
