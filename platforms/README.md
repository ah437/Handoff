# Platform packages

What each platform needs so it can talk to the hub.

> **Not deployed yet.** I haven't had a live Salesforce org or ServiceNow instance to run these on. What I have checked is listed below.

| Package | Contents | Checked so far |
|---|---|---|
| [salesforce](salesforce) | Four Account fields, a settings object, a limited permission set, an Apex trigger, a queueable class and an Apex test | XML is well formed. The expected signature in the test comes from the hub's own code. **The Apex has not been compiled.** |
| [servicenow](servicenow) | A Script Include and a Business Rule | The script runs in Node with stand-ins for ServiceNow's classes, and a real local hub accepts its signature: `node platforms/servicenow/test_with_hub.js` |

Setup steps are in [doc 13](../docs/13-connect-live-accounts.md).
