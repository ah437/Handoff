# 13. Connecting real accounts

> **I have not tested this part.** The project has only run against the local sandbox. These are the steps I would follow with a free Salesforce Developer Edition org and a ServiceNow Personal Developer Instance. Menu names change, so check the vendor documentation.

## Salesforce

1. Create four custom fields on Account (text): `Billing_Customer_Id`, `Service_Account_Id`, `Onboarding_Case`, `Onboarding_Status`.
2. Create an integration user that can read Opportunity, Account and Contact, and edit only those four fields.
3. Create an app that allows the OAuth client credentials flow, with the integration user as its run-as user.
4. Set `CRM_URL` to the org's My Domain address, plus `CRM_CLIENT_ID` and `CRM_CLIENT_SECRET`.
5. Send the webhook when a deal closes. A Flow can call an address but can't sign the body, so this needs a small Apex trigger that queues a callout and signs it with `Crypto.generateMac('HmacSHA256', ...)`.

## ServiceNow

1. Activate Customer Service Management, which provides the account, contact and case tables.
2. Add a text field `u_crm_id` to `customer_account` and `customer_contact`. Cases already have `correlation_id`.
3. Create an OAuth client that allows the client credentials grant, tied to a user limited to those three tables.
4. Set `DESK_URL`, `DESK_CLIENT_ID` and `DESK_CLIENT_SECRET`.
5. Add a Business Rule on case state changes that sends the signed webhook.

## Then

- The hub must be reachable over HTTPS for webhooks to arrive. Until then, use the missed-deal check.
- Set a new `WEBHOOK_SECRET` and `CONSOLE_PASSWORD`. Never keep the sandbox values.
- Keep billing pointed at the sandbox.
- Run the six [UAT scripts](08-testing-and-uat.md) and write down what differed. I expect date formats, required fields and duplicate rules to be the first surprises.
