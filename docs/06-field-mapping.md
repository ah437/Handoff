# 6. Field mapping

The code is in `hub/mapping.py`.

| CRM | Billing (XML) | Service desk | Rule |
|---|---|---|---|
| Account.Id | externalRef | account.u_crm_id | Makes retries safe |
| Account.Name | companyName | account.name | Trim spaces. Required. |
| Account.BillingStreet | street | account.street | Required |
| Account.BillingCity | city | account.city | Required |
| Account.BillingState | region | account.state | |
| Account.BillingPostalCode | postalCode | account.zip | Billing rejects spaces, so `L1S 2J1` becomes `L1S2J1`. Required. |
| Account.Phone | phone | account.phone | |
| Contact.Id | | contact.u_crm_id | |
| Contact.LastName, FirstName | | contact.last_name, first_name | Last name required |
| Contact.Email | billingEmail | contact.email | Lower case. Required. |
| Opportunity.Id | | case.correlation_id | One case per deal |
| Opportunity.Name, Amount, CloseDate | | case.description | |

**Written back to the CRM account**

| CRM field | From |
|---|---|
| Billing_Customer_Id__c | Billing `id` |
| Service_Account_Id__c | Service desk account `sys_id` |
| Onboarding_Case__c | Case `number` |
| Onboarding_Status__c | Case state, or the reason the handoff is waiting |

## Matching rules

| Signal | Weight |
|---|--:|
| Name similarity, after removing Ltd, Inc. and similar, and aligning spellings such as Harbour/Harbor | 0.60 |
| Same postal code | 0.25 |
| Same phone number or company email domain | 0.15 |

A score of 0.92 or more links automatically. From 0.65 up to 0.92, a person decides. Below 0.65, a new customer is created. If two candidates both reach 0.92, a person decides.

The weights and cut-offs are my starting judgement. At a real customer I would score a few hundred known pairs with the billing team first, then change the cut-offs on the **Settings** page. It replays past pairs first and warns if a change would go against what a person already decided. Starting values are in `config/rules.json`.
