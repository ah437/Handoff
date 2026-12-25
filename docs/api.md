# Service requests API

For the person who looks after the customer's website. It does one thing: send in a service request and get back a booked visit.

There's working code in [`examples/website/northline.py`](../examples/website/northline.py) (Python, nothing to install) and a [Postman collection](../postman/service-requests.postman_collection.json) that signs its own requests.

## Send a request

```
POST /service/v1/requests
Content-Type: application/json
X-Connection: brightwater-web
X-Timestamp: 1798761600
X-Signature: 63bcdfb455463067ff66cf1ad35b3cd69cf0d95b3d484f2c6ca8303b271723d3

{"id": "form-1042", "customer": "C-1006", "summary": "No cooling", "urgency": "urgent"}
```

| Field | | |
|---|---|---|
| `id` | required | Your own ID for this request, up to 80 characters |
| `customer` | required | Customer number. Old numbers work too |
| `summary` | required | What's wrong |
| `urgency` | optional | `urgent` (next day) or `routine` (within five days, the default) |
| `phone`, `equipment` | optional | A callback number, and a serial number |

You get back `201`:

```json
{"request": "SR-00009", "id": "form-1042", "customer": {"number": "C-1006", "name": "Eagle Market Ltd."},
 "status": "booked", "covered_by": "SC-5001", "visit_date": "2026-12-26", "note": null, "call": 12}
```

If `status` is `quote`, the customer has no active contract. No visit is booked, and the office will call them.

`GET /service/v1/requests/form-1042` returns the same thing later. Sign it with an empty body.

## Sign it

Join the timestamp, a dot and the body, then take the HMAC-SHA256 with your key and write it in hex.

```python
body = json.dumps(data).encode()
stamp = str(int(time.time()))
signature = hmac.new(key.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
```

**Sign the same bytes you send.** If your code turns the data into JSON a second time, accented letters can come out differently and the signature won't match.

To check your code, sign the exact body at the top of this page with the timestamp `1798761600` and the key `local-demo-key-not-secret`. You should get the signature shown there. The timestamp is old, so don't send it.

## Try again safely

If you don't get an answer, send the same request again with the **same `id`**. You'll get `200` with `"repeat": true` instead of a second visit. Make the `id` when the form is opened, not when it's sent.

## When it says no

Every refusal has a code, a message and what to do about it:

```json
{"error": {"code": "clock", "message": "The timestamp is 540 seconds behind our clock. The limit is 300.", "fix": "Fix the clock on the calling server."}, "call": 11}
```

| Status | Code | Usually means |
|---|---|---|
| 400 | `bad_json` | The body isn't a JSON object |
| 401 | `missing_header`, `unknown_connection` | A header is missing or the connection ID is wrong |
| 401 | `bad_timestamp` | Milliseconds instead of seconds |
| 401 | `clock` | Your server's clock is more than five minutes off |
| 401 | `bad_signature` | Wrong key, or the body changed after signing |
| 401 | `old_key` | The key was replaced more than a day ago |
| 403 | `paused` | Someone paused the connection in Odoo |
| 404 | `not_found` | No request with that ID came from you |
| 409 | `id_reused` | Same ID, different request |
| 413 | `too_large` | Over 64 KB |
| 422 | `missing_field`, `too_long`, `bad_urgency` | Something in the form needs fixing |
| 422 | `unknown_customer` | No customer has that number |

Don't retry a 4xx answer, because it will say the same thing. Send us the `call` number and we can see exactly what arrived.
