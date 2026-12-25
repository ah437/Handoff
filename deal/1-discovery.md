# 1. Discovery

Notes from the first call with Brightwater Mechanical, which services heating and cooling equipment in Ontario, Quebec and New York. The company and the call are made up. I wrote them first and built from them, so the requirements had to come from somewhere other than the features I already had.

## Who was there

| Person | Job | What they care about |
|---|---|---|
| Dana Okafor | Office manager, signs off | Not repeating the last system change |
| Marcus Bell | Dispatcher | Less typing, no surprises in the morning |
| Priya Raman | Bookkeeper | A contract total she can report to the bank |

Nobody from their web company joined. The website link depends on them, so that's a risk.

## How it works today

```mermaid
flowchart LR
    C[Customer fills in<br/>the website form] --> E[Email] --> M[Marcus retypes it]
    M --> S1[(Equipment<br/>spreadsheet)]
    D[Dana] --> S2[(Customer list)]
    D --> S3[(Contract list)]
    S1 & S2 & S3 --> V[Marcus plans visits<br/>from memory]
    S3 --> P[Priya adds up<br/>the total by hand]
```

## What I asked, and why

| Question | What I was trying to find out | What they said |
|---|---|---|
| "What happened the last time you changed systems?" | What they're afraid of | "We were finding holes for a year." |
| "Walk me through a no-heat call from this week." | How it really works, not how it should | It took four steps and two spreadsheets |
| "How do you find out a contract is ending?" | Whether money is being lost | "Usually when the customer calls." |
| "How many hours go into copying things over?" | A number for the business case | 10 to 16 hours a week, for the whole office |
| "What would make you say no?" | The real deal breakers | Losing data, or being down for a day |
| "Who else has to agree?" | Who's missing from the call | The owner, but only on price |

## What I took away

- They're asking for software, but what they want is to not get burned again. The proof has to come before the pitch.
- Nobody knows which contracts have ended. I guessed their own file could answer that. It did: [17 of them](3-proof-of-concept.md#what-the-files-showed).
- Two of their wishes, QuickBooks and working offline, are things I'd have to say no to.

**Next step agreed:** they send the three spreadsheets, and I come back with what's in them.
