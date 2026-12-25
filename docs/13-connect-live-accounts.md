# 13. Connecting real accounts

> **I have not tested this part.** The project has only run against the local sandbox. These are the steps I would follow with a free Salesforce Developer Edition org and a ServiceNow Personal Developer Instance. Menu names change, so check the vendor documentation.

## Salesforce

1. Deploy the package: `cd platforms/salesforce && sf project deploy start --test-level RunLocalTests`. It adds four Account fields, the trigger, the class and the permission set.
2. Create an integration user and give it the **Handoff Integration** permission set. Salesforce needs edit access on Account to change those fields, so check the user has no other field access.
3. Create an app that allows the OAuth client credentials flow, with the integration user as its run-as user.
4. Set `CRM_URL` to the org's My Domain address, plus `CRM_CLIENT_ID` and `CRM_CLIENT_SECRET`.
5. In Setup, fill in **Handoff Settings** with the webhook address and secret, and add the hub to Remote Site Settings. Custom settings are not encrypted, so limit who can open Setup.

## ServiceNow

1. Activate Customer Service Management, which provides the account, contact and case tables.
2. Add a text field `u_crm_id` to `customer_account` and `customer_contact`. Cases already have `correlation_id`.
3. Create an OAuth client that allows the client credentials grant, tied to a user limited to those three tables.
4. Set `DESK_URL`, `DESK_CLIENT_ID` and `DESK_CLIENT_SECRET`.
5. Create a Script Include from `platforms/servicenow/HandoffWebhook.js` and an async Business Rule from `business_rule.js`. Set the two system properties named at the top of the script.

## Single sign-on

1. Register a web app in the identity provider (Okta, Microsoft Entra ID or similar) with the redirect address `https://<hub>/auth/callback`.
2. Send group names in the ID token as a `groups` claim. Some providers send group IDs instead; put those in `config/roles.json`.
3. Set `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, a new `SESSION_SECRET`, and `HTTPS_ONLY=true`.

## Then

- The hub must be reachable over HTTPS for webhooks to arrive. Until then, use the missed-deal check.
- Set a new `WEBHOOK_SECRET` and `CONSOLE_PASSWORD`. Never keep the sandbox values.
- Keep billing pointed at the sandbox.
- Open **Launch** and run the connection checks. They catch missing fields, locked fields and leftover sandbox secrets.
- Run the [UAT scripts](08-testing-and-uat.md) and write down what differed. Some scripts use sandbox buttons, so you will need to adapt them. I expect date formats, required fields and duplicate rules to be the first surprises.
