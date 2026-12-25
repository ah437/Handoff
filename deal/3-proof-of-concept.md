# 3. Proof of concept

**The deal:** give us your three real spreadsheets and answer our questions. If any of your seven tests fail, you've lost an afternoon. Nothing is kept until you say so.

## What the files showed

These came out of Brightwater's own files. The first was there right away, and the others settled once the questions were answered:

- **17 contracts have ended, but the list still says active.** They were worth $91,592 a year.
- **16 active contracts end in the next 90 days**, worth $80,733 a year.
- **100 customers have equipment but no active contract.**
- **146 pieces of equipment are more than 15 years old.**

There were 13 questions. The biggest covers 596 rows where nothing says if 06/01/2019 is January or June.

## Results

These come from a real run with the example files. The tests run while the customer's data is loaded, then everything is taken back out.

| Test | Result | What we saw |
|---|---|---|
| Nothing gets lost | Passed | 977 rows: 971 loaded, 5 merged, 1 left out |
| The contract total matches | Passed | 657,019.00 on both sides |
| Every active contract has a visit | Passed | 55 of 80 have one. The other 25 end before their next is due |
| You can see what's ending | Passed | 16 contracts, the same as in the file |
| Website requests reach the right customer | Passed | A test request was booked under the right contract |
| Old customer numbers work | Passed | All 4 merged numbers lead to the right customer |
| Down for less than an hour | Passed | The move took about a second |

Seven out of seven can look suspicious, so it's worth knowing they can fail. Run it with questions still open and "nothing gets lost" fails, because rows are still waiting. Nobody can type in a result, not even through the API.

## What it's worth

| First year | If the low guesses are right | If the high ones are |
|---|---|---|
| Office time saved | $5,760 | $20,429 |
| Kept from renewals that were slipping | $4,580 | $14,655 |
| Setup and subscription | -$12,000 | -$10,500 |
| **Left over** | **-$1,660** | **$24,584** |
| Months to pay back the setup | 16.6 | 1.9 |

The low column takes the bad end of every guess, and in that case it doesn't pay off in the first year. I'd rather say that myself than have Priya work it out.

Renewals only count what's left after paying for the visits, not the whole contract. The prices are made up. Two guesses matter most: how much copying goes away, and how many customers would have renewed. The first can be measured within a month.

## What I'd recommend

Go ahead, starting with the data and the visits. Those cover both of Dana's deal breakers and don't depend on the web company. Add the website as soon as their developer has time. Leave QuickBooks as a separate decision.

Slides for the meeting: [brightwater-deck.pptx](brightwater-deck.pptx), with speaker notes.
