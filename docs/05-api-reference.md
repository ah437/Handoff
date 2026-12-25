# 5. API reference

With the app running, FastAPI also publishes an interactive version at `http://127.0.0.1:8000/docs`.

## Webhooks

Both webhooks need these headers:

| Header | Value |
|---|---|
| `X-Timestamp` | Unix time in seconds. Refused if more than 5 minutes old. |
| `X-Signature` | HMAC-SHA256, in hex, of `timestamp + "." + raw body`, using the shared secret |

### POST /webhooks/crm

```json
{"opportunity_id": "006SBX000000001"}
```

### POST /webhooks/servicedesk

```json
{"case_number": "CS0001041", "state": "10", "updated_at": "2027-01-11T14:05:00Z"}
```

| Response | Meaning |
|---|---|
| 202, `accepted: true` | Stored, and will be processed |
| 202, `accepted: false` | Already received. Nothing more to do. |
| 401 | Signature missing, wrong or too old |
| 422 | A field has the wrong format. The body names the field. |

## Operations

These need the console login (HTTP Basic).

| Call | Use |
|---|---|
| `GET /health` | Returns 200 when the app and database are up. No login. |
| `GET /api/runs/{id}` | One handoff, with its steps, as JSON |
| `POST /api/reconcile` | Looks for deals closed in the last 30 days that never arrived |

## Outside calls the hub makes

| System | Call | When |
|---|---|---|
| CRM | `POST /services/oauth2/token` | Token missing, expired or refused |
| CRM | `GET /services/data/v62.0/sobjects/{type}/{id}` | Read opportunity and account |
| CRM | `GET /services/data/v62.0/query` | First contact; missed-deal check |
| CRM | `PATCH /services/data/v62.0/sobjects/Account/{id}` | Write IDs and status |
| Service desk | `POST /oauth_token.do` | Token missing, expired or refused |
| Service desk | `GET`, `POST /api/now/table/{table}` | Look for a record, then create it |
| Billing | `GET /customers?name=` or `?postalCode=` | Duplicate search |
| Billing | `POST /customers` | Create. Repeating the same reference returns the first record. |
