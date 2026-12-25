# Handoff

[![Tests](https://github.com/ah437/Handoff/actions/workflows/tests.yml/badge.svg)](https://github.com/ah437/Handoff/actions/workflows/tests.yml)

An Odoo app that moves a new customer's spreadsheets into their new system, and shows that nothing got lost along the way.

![The customer answers questions, the move is rehearsed, and the customer approves it](docs/images/handoff.gif)

## The problem

When a company buys new software, someone has to move their old data into it. It usually arrives as a few spreadsheets that don't agree with each other. The same customer is in there twice, a contract has no price, and nobody can tell if 06/01/2019 means January or June.

It's easy to guess, load it and find the mistakes months later. I wanted to build something that asks instead of guessing, and that lets the customer see the result before it's final.

The example customer is Brightwater Mechanical, a made-up company that services heating and cooling equipment. It has 180 customers, 650 pieces of equipment and 141 service contracts, spread over three messy files.

## How it works

1. **Read the files.** Handoff works out which list is which and where each column goes. It fixes the safe things by itself, like phone formats and amounts written as `27 500,00 $`.
2. **Ask the customer.** Anything that needs a decision becomes a plain question on a private page. The customer doesn't need an account.
3. **Rehearse.** It does the whole move for real inside the database, checks the result, then rewinds so nothing is left behind.
4. **Get approval.** The customer sees how the rehearsal compares with their files and signs off. If any file or answer changes the result after that, the approval no longer counts.
5. **Go live.** The same load runs again and is kept this time. Either everything goes in or nothing does.
6. **Follow up.** It can load newer files without overwriting edits people have made in Odoo. It can also undo the move, but not once someone has started working with the data.

![The check a customer sees before they approve](docs/images/rehearsal.png)

Every row in the files ends up loaded, merged, left out with a reason, or waiting for an answer. The totals have to add up before a move can go live.

## Built with

- **Odoo 19** and **Python** for the app, screens, access rights and customer page
- **PostgreSQL** for the data, with savepoints for the rehearsal
- **Odoo's JSON-2 API** for a small command line tool
- **Docker** and **GitHub Actions** to run it and test it

The part that reads and checks files is plain Python and doesn't know about Odoo, so it can be tested in seconds.

```
addons/handoff/engine/      reads files, matches columns, finds problems
addons/handoff/             the Odoo app: questions, rehearsal, go-live, undo, customer page
addons/service_contracts/   a small app for contracts and visits, which the data moves into
tools/                      command line tool, sample files, accuracy check
```

## Try it

You need Docker.

```
git clone https://github.com/ah437/Handoff.git
cd Handoff
./start.sh
```

Open http://localhost:8069, sign in with `admin` / `admin`, and open Handoff. Brightwater is already there with 13 questions waiting. **Customer's Page** shows what the customer sees.

To use the command line tool, make an API key in your Odoo profile first. The commands are at the top of [`tools/handoff_cli.py`](tools/handoff_cli.py).

## Testing

There are 44 tests for the file reading and 35 that run inside Odoo. They cover the customer page, the access rights, undo, and what happens when something fails halfway.

I also made a generator for messy files that knows the right answers. Over 200 made-up customers (about 192,000 rows), Handoff asked about every problem I had planted, and every value matched after the answers went in. That's a good check on the logic, but I wrote both sides of it, so real files will have problems I didn't think of. On column names it hadn't seen before, it matched 75 of 78 and left the other 3 for a person.

A customer with 10,599 rows took about 7 seconds to rehearse on a two-core machine.

## Limits

- It handles three lists: customers, equipment and service contracts.
- It uses one currency.
- Anyone who has the customer's link can answer and approve, so the link has to be kept private. A real rollout should add a sign-in.
- It hasn't been used with a real company.

Odoo already has an import tool, and it's fine for one clean file. Handoff is for several files that depend on each other and need the customer's input.

## More

- [How it's designed, and why](docs/design.md)
- [Plan for moving a customer](docs/move-plan.md)
- [Demo script](docs/demo.md)

I used an AI assistant while building this. Licensed under [LGPL-3](LICENSE), like Odoo Community.
