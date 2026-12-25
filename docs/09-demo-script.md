# 9. Customer demo script

Use the [slides](pitch-deck.pptx) for the opening and the ask, and the live product for everything between. The slides have speaker notes. About 10 minutes. Audience: Dana, Priya, Tom, Marcus and Elise.

**Before you start:** run `curl -X POST http://127.0.0.1:9000/control/reset`, use an empty hub database, sign in as **Sam Rivera**, and open the sandbox and console side by side.

| Time | Show | Say |
|---|---|---|
| 0:00 | Nothing yet | "You told us customers wait about three and a half days for a first call, and that Harbour Foods was billed twice. I'll show both of those today." |
| 1:00 | Sandbox: Cedar Point has nothing in billing or the service desk | "This is a signed deal that nobody outside sales knows about." |
| 1:30 | Close the deal, open the console | "Sales did what they already do. Billing and the service desk now have the customer." |
| 3:00 | Close Harbor Foods | "Priya, this is your case. The spelling is different, so the system stops and asks." |
| 4:00 | Compare the records, link them | "It shows why it thinks they match. Your team decides, and we keep a record of who did." |
| 5:30 | Close Tamarack | "The contact email is missing. Marcus sees that on the account, in words." |
| 6:30 | Take billing down, close Granite Ridge | "Billing is restarting. Elise, nobody has to do anything." Wait for Done. |
| 8:00 | Open a step in Granite Ridge | "This is what you would look at if someone called you." |
| 9:00 | **Discover** page, change one number they disagree with | "These use the figures we agreed. Tell me which one looks wrong and we'll change it now." |
| 9:45 | Next step | "Can we agree on the week 1 session with Priya and Marcus?" |

## Shorter versions

| Audience | Show | Skip |
|---|---|---|
| Executive, 5 minutes | Cedar Point, Harbor Foods, the business case | Steps, retries, settings |
| IT, 10 minutes | Sign in as Tom to show limited access, take billing down, open a step, run the **Launch** checks | Business case |
| Existing customer | **Success**, then the customer review. Start with what they got, end with what you suggest | Everything pre-sales |

## Questions to expect

| Question | Answer |
|---|---|
| Why not use Zapier? | It would handle the simple path and cost less to start. It is weaker at stopping for Priya's decision and resuming. If you drop that need, I'd look at it again. |
| What if it links the wrong customer? | Only very strong matches link by themselves. Billing sets that level. A wrong link has to be corrected in all three systems, so I'd start strict. |
| What if the hub is down? | Deals can still be closed. When it is back, the missed-deal check finds what it didn't receive. |
| Who can see customer contacts? | People you put in a Handoff group. They sign in with your company account, and your own groups decide who sees what. |
| Does this work with our real systems today? | Not proven yet. It runs against stand-ins that copy the API shapes. Weeks 2 and 3 exist to prove it on your test systems. |
| Can it send invoices? | Not in this phase. A wrong invoice costs more than a late one, so I'd get the customer records right first. |
