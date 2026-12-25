# Plan for moving a customer

This is written for Brightwater, but it would work for a similar customer.

## Before anything is promised

Ask for a sample of the files, load them and choose **Check Files**. The report shows how many rows there are, which columns are unclear and what needs answering, with a rough guess at the hours. The numbers behind that guess are mine and aren't based on past projects.

Questions to ask the customer:

- Which spreadsheet does the team trust when two of them disagree?
- Who can decide things like which duplicate to keep? They should be the one with the link.
- Do you need ended contracts, or only active ones?
- Is anyone still changing these files? When can they stop?
- What has to work on the first morning?

## The steps

| Step | Who | Done when |
|---|---|---|
| Collect the files | Customer | All three lists are in |
| Check the columns | Consultant | Nothing is marked unclear |
| Answer the questions | Customer | None are left |
| Rehearse | Consultant | Every check says it matches |
| Look at the result and approve | Customer | Their name is on it |
| Go live | Lead | Every check matches again |
| Try real work in Odoo | Customer | They accept the move |

## Go-live day

1. The customer stops changing the spreadsheets and sends the last versions.
2. Check the files. Answer anything new.
3. Rehearse and get the approval again if anything changed.
4. Go live. If a check fails, nothing is loaded and the customer keeps working in the spreadsheets.
5. Have the customer open five records they know well.

**Undo or fix forward?** If it's wrong and nobody has started working, undo. If people have started, keep it and fix the records, because undoing would throw away their work.

## The weeks after

The **Since Go-live** tab counts how many moved customers and pieces of equipment someone has worked on, and how many active contracts have had a visit. If those stay near zero, call the customer. They may have gone back to the spreadsheet.

## If something goes wrong

| What you see | What to do |
|---|---|
| "That file couldn't be opened" | Ask for it saved again as .xlsx or .csv |
| A column went to the wrong place | Open the file on the Files tab, change it, check again |
| "Something changed since the last rehearsal" | Rehearse again, then ask for approval again |
| A rehearsal failed | Open it on the Rehearsals tab. Each failed record has a reason |
| "Not undone" | Read which records were touched. Fix forward instead |
