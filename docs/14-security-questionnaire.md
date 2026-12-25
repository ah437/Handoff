# 14. Security questionnaire

Larger customers send one of these before they buy. These answers describe the project as it is, including the gaps. "No" with a plan is more useful to a security team than a vague "yes".

| Question | Answer | Detail |
|---|---|---|
| How do users sign in? | Single sign-on | OpenID Connect, authorization code flow with PKCE. Tested against the sandbox provider only. |
| Is multi-factor sign-in supported? | Through your provider | The hub doesn't handle it. Your provider's policy applies. |
| Is access based on roles? | Yes | Six roles, mapped from your groups and checked on the server for every request |
| Are there shared accounts? | One | A local admin account for scripts and emergencies. Change its password and limit who knows it. |
| How do systems authenticate to each other? | OAuth 2.0 or API key | Client credentials for the CRM and service desk. Billing only supports a key. |
| Are incoming webhooks verified? | Yes | HMAC-SHA256 with a five-minute limit. Repeats are ignored. |
| Is data encrypted in transit? | Depends on hosting | The hub must sit behind HTTPS. The launch page blocks go-live until secure cookies are on. |
| Is data encrypted at rest? | Depends on hosting | Use an encrypted database volume. The application doesn't encrypt fields. |
| What personal data is stored? | Business contacts | Name, email, phone and address, in the step log, saved run data, match log and review records |
| How long is it kept? | Not decided | The runbook has queries that clear the step log, run data and match log. Review records still need a rule. Agree the period with the customer. |
| Is there an audit trail? | Partly | Sign-ins, decisions, rule changes and support actions are recorded. The log can be edited by a database administrator. |
| Are secrets kept out of code and logs? | Yes | Environment settings. A test checks the step log for tokens and keys. |
| Do you use AI? | Optional, off by default | Drafts support replies from redacted facts. Never receives names or contact details. A person saves every reply. |
| Has it had a penetration test? | No | Required before real customer data |
| Do you hold SOC 2 or ISO 27001? | No | This is a student project |
| Is there a disaster recovery plan? | No | Backups depend on hosting. The implementation plan includes one restore test. |
