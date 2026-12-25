# Demo script

About eight minutes. Run `./start.sh` first and keep two windows open: Handoff, and the **Customer's Page**.

**1. Start with the files (1 min).** Open `samples/` and show the contracts file. Point out an amount written as `27 500,00 $` and a status that says "On hold - see marcus". Ask how they'd load this today.

**2. What it worked out (1 min).** Open Brightwater. Show the three files, then the **Tidied** tab. These are the fixes that didn't need anyone.

**3. What it refused to guess (2 min).** Switch to the customer's page. The first question covers 596 rows, because nothing in the column says whether the day or the month comes first. Answer it, then a duplicate, then the rest. The missing amount is $20,150.50, and the other answers are in `samples/truth.json`.

**4. Rehearse (1 min).** Go back to Handoff and choose **Rehearse**. Then search for one of the customers in Contacts. It isn't there, because the rehearsal was rewound.

**5. Approve and go live (2 min).** On the customer's page, go through the checks and sign. Choose **Go Live** and open a contract. It has its customer, equipment and a first visit planned.

**6. Change something (1 min).** Edit a customer's city, then choose **Undo**. It refuses and says which record was touched.

## Questions people might ask

**Doesn't Odoo already import spreadsheets?**
Yes, and I'd use that for one clean file. It doesn't link several files, ask the customer anything, or compare the result with the original.

**What if our columns are different?**
It matches them by name and by what's in them, and marks the ones it isn't sure of. A person can change any of them. A list it doesn't know, like invoices, would need new code.

**What if it breaks halfway?**
Go-live is one transaction, so nothing is loaded.

**Is it safe to send our data?**
The page needs a private link, and in the demo everything stays on your machine. I'd want a sign-in and an expiry on the link before using it with a real customer.

**Has anyone used it?**
No. It's a student project tested on data I made up.
