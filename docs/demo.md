# Demo script

About twelve minutes, for Dana, Marcus and Priya. Run `./start.sh`, then keep three tabs open: the proposal, Odoo, and the website (`python examples/website/site.py`).

Show the thing they're worried about first. The features can wait.

**1. Their own numbers (2 min).** Open the proposal page. "You sent us three files. Seventeen contracts in there have ended, but the list says they're active." Ask Dana about Garrison Foods, then let her talk.

**2. What we didn't guess (2 min).** Go to **Your move**. The first question covers 596 rows, because nothing says whether the day or the month comes first. Let Dana answer it. The rest of the answers are in `samples/truth.json`.

**3. Prove it (2 min).** In Odoo, choose **Rehearse** and open **Requirements**. Each test now says Proven, with the evidence. Then search for one of the customers in Contacts. They aren't there, because it was all taken back out.

**4. Approve and go live (1 min).** Dana types her name on her page. Choose **Go Live**.

**5. The part Marcus came for (2 min).** On the website, send a request for customer C-1006. Switch to Requests in Odoo. It's booked, with nobody typing. Send one for C-1393 and it says "Needs a quote", because their contract ended.

**6. What we can't do (1 min).** Go back to the proposal and point at QuickBooks and working offline. Say it before they ask.

**7. The money (2 min).** Show both columns, including the one that's $1,660 short after a year. Ask which guess they trust least.

## If something breaks

- **Odoo is slow to start:** use the browser demo for steps 1 and 2. It does the same thing without Odoo.
- **The website says to call the office:** open Connected Systems and read What's Wrong out loud. Fixing it live is a better demo than the one you planned.
- **You don't know the answer:** say so, write it down, and say when you'll reply.

## Questions they might ask

**"Can't Odoo already import spreadsheets?"** (Priya)
Yes, and for one clean file I'd use that. It doesn't link three files together, ask you what a row means, or compare the result with the original.

**"What if it breaks halfway?"** (Dana)
Then nothing goes in. It's all or nothing, and you keep working in the spreadsheets.

**"How is this different from the last time?"** (Dana)
Last time you found the holes afterwards. This time you see the result before you say yes.

**"Our web guy is busy until March."** (Marcus)
Then we start without the website. Everything else still works, and requests keep coming by email until he's free.

**"It's too expensive."** (the owner)
It might be. If the low guesses are right, you're behind after a year. Let's measure how long the copying takes for two weeks, since that's the number that decides it.

**"Who else uses it?"**
Nobody. It's a student project tested on data I made up.
