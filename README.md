# Handoff

**Handoff helps a software company win a new customer, move them off their old spreadsheets, and keep things running afterwards.**

![Rows leave three messy spreadsheets. Handoff asks about an unclear date, checks all 977 rows, and then a request from the customer's website becomes a booked visit.](docs/images/handoff.gif)

## The problem

When a business buys new software, its old data has to come along. That usually means a few spreadsheets that don't agree. The same customer is in there twice, a contract has no price, and nobody knows if 06/01/2019 means January or June.

Most of the time someone guesses, and the mistakes show up months later. That's how companies end up not trusting their new system.

Handoff doesn't guess. It asks the customer, does a full practice run, and only goes live after they've seen the result and said yes.

## Who it's for

The people at a software company who work with customers: the engineer who gives the demo, the consultant who sets things up, and the person who gets the call when something breaks. Their customer uses it too, through a private web page.

## What happens when you use it

I built it around one example. **Brightwater Mechanical** services heating and cooling equipment and runs on three spreadsheets. The company is made up, and so are its files.

| | What happens | What Brightwater gets |
|---|---|---|
| **1. Look** | They send their spreadsheets, and Handoff reads them. | A page showing 17 contracts that ended without anyone noticing, worth $91,592 a year. |
| **2. Ask** | Anything unclear becomes a simple question. | 13 questions they can answer on a web page, without an account. |
| **3. Prove** | Everything is moved for real, tested against what they asked for, then taken back out. | Proof with their own data, before they pay for anything. |
| **4. Move** | They approve, and the same move runs again and stays. | One system in place of three spreadsheets. It's all or nothing. |
| **5. Connect** | Their website sends service requests straight in. | A booked visit, with nobody retyping an email. |
| **6. Support** | Handoff watches the connection and explains what went wrong. | A clear answer when something stops working. |

![Seven things the customer asked for, each marked Proven with the evidence next to it](docs/images/proven.png)

The last two rows are things the customer wanted that aren't included. They stay on the list, so nobody finds out after buying.

## When something breaks

Say Brightwater calls and tells you some website requests never arrive. Handoff compares the calls that failed with the ones that worked, then says what's different.

![Handoff explains that only messages with accented letters are failing, so the key is right and the encoding is wrong](docs/images/diagnosis.png)

There are [five support cases](support/README.md) like this one. You can recreate each problem, try to solve it, then read how I did and what I'd write back.

## Try it

You need Docker.

```
git clone https://github.com/ah437/Handoff.git
cd Handoff
./start.sh
```

Open http://localhost:8069 and sign in with `admin` / `admin`. Brightwater is waiting in the Handoff app. To see the website part, clear it with `docker compose down -v`, run `./start.sh live`, then `python examples/website/site.py`.

## The whole deal, start to finish

I also wrote what you'd need to actually sell this and set it up:

1. [Discovery](deal/1-discovery.md): what I asked on the first call, and why
2. [Requirements and solution](deal/2-solution.md): what they need, the options, and what I'd recommend
3. [Proof of concept](deal/3-proof-of-concept.md): the results, and whether it's worth the money
4. [Rollout](deal/4-rollout.md): the plan, the tests they run themselves, and training
5. [First month](deal/5-first-month.md): what improved and what didn't
6. [Slides](deal/brightwater-deck.pptx) and a [demo script](docs/demo.md) for the meeting

## How it's built

- **Odoo 19**, a real business system, holds the customers, contracts and visits. Handoff is three apps inside it, written in **Python**.
- **PostgreSQL** makes the practice run possible. Everything is loaded for real, checked, and rolled back.
- **A REST API** takes requests from the customer's website. Each one is signed, and sending the same one twice only books one visit. There's a [guide](docs/api.md) and a **Postman** collection.
- **Docker** and **GitHub Actions** run and test it.

The part that reads spreadsheets is plain Python, so it also runs in a web page with nothing to install. To see it: `python tools/build_site.py _site && python -m http.server -d _site 8000`.

If you want the reasoning behind these choices, read [how it's designed](docs/design.md).

## Does it work?

- 104 automated tests, plus 20 checks on the API in Postman. They run on every change.
- On 200 made-up customers (about 192,000 rows), it asked about every problem I had planted, and every value came out right.
- A customer with 10,599 rows takes about 10 seconds to test.

I wrote both the messy files and the checker, so real files will have problems I didn't think of. No real company has used it. The first-month results are simulated and say so on the page. Before real use, the customer's page would need a proper sign-in, because right now a private link is enough.

I used an AI assistant while building this. Licensed under [LGPL-3](LICENSE), the same as Odoo.
