# 4. Rollout

## The steps

| Step | Who | Done when |
|---|---|---|
| Send the latest files | Customer | All three lists are in |
| Check the columns | Consultant | Nothing is marked unclear |
| Answer anything new | Customer | No questions are left |
| Rehearse | Consultant | Every check says it matches |
| Look at the result and approve | Customer | Their name is on it |
| Go live | Lead | Every check matches again |
| Connect the website | Their web developer | A test request shows up in Odoo |
| Try real work | Customer | The test below passes and they accept |

## Go-live day

1. The customer stops changing the spreadsheets and sends the last versions.
2. Check the files. Answer anything new.
3. Rehearse and get the approval again if anything changed.
4. Go live. If a check fails, nothing is loaded and they carry on in the spreadsheets.
5. Have them open five records they know well.

**Undo or fix forward?** If something is wrong and nobody has started working, undo it. Once people have started, fix the records instead, because undoing would throw away their work.

## Acceptance test

The customer does this, not us. We watch and write down where they hesitate.

| As | I want to | So I do this | And I should see |
|---|---|---|---|
| Dana | find a customer by an old number | Search for C-9000 in Contacts | Meadow Market, with its current number |
| Dana | see what's ending | Open Contracts and choose Ends Within 90 Days | The next ones to call |
| Marcus | get website requests without typing | Fill in the website form | A booked visit in Requests |
| Marcus | finish a visit | Mark it done | The next one planned by itself |
| Marcus | handle a customer with no contract | Send a request for C-1393 | "Needs a quote", and why |
| Priya | trust the total | Open Contracts and read the total | The number from the approved report |

## Showing people how to use it

Half an hour each, using their own work for that day. Nobody needs a tour of every screen.

- **Dana:** contracts that are ending, then the customer page.
- **Marcus:** requests and the visit calendar. Finish three real visits together.
- **Priya:** the contract total and the report that explains it.

Then leave them alone for a day and come back to ask what they went back to the spreadsheet for.

## If something goes wrong

| What you see | What to do |
|---|---|
| "This Excel file couldn't be opened" | Ask for it again as .xlsx or .csv |
| A column went to the wrong place | Change it on the Files tab and check again |
| "Something changed since the last rehearsal" | Rehearse again, then ask for approval again |
| A rehearsal failed | Open it on the Rehearsals tab. Each failed record has a reason |
| "Not undone" | Someone has started working. Fix forward |
| Website requests stop | Open Connected Systems and read What's Wrong. See the [support cases](../support/README.md) |
