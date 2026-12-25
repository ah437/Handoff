# Case 2: "Some requests never arrive"

> Some requests from the website never arrive. Marcus thinks it's mostly our Montreal customers.
> Dana

## What I checked

```sql
SELECT id, status, code, body::json->>'summary' AS summary FROM service_call ORDER BY id DESC LIMIT 5;
```
```
 id | status |     code      |             summary
----+--------+---------------+---------------------------------
 18 |    201 | ok            | Thermostat is blank
 17 |    401 | bad_signature | Fuite d'eau près du compresseur
 16 |    201 | ok            | Loud fan on the roof
 15 |    401 | bad_signature | Pas de chaleur à l'étage
 14 |    201 | ok            | No heat upstairs
```

A wrong key would fail every time, and three of these worked. So what's different about the two that failed? Marcus was close. It's not Montreal, it's the accents.

To be sure, I'd send "Pas de chaleur" with no accent (works) and "No heat à" with one (fails).

## Cause

Their code turns the request into JSON twice, once to sign it and once to send it. One writes `é` as `\u00e9` and the other writes the letter itself. It means the same thing, but the bytes are different, so the signature doesn't match.

## What I'd send

To their web developer:

> The signature fails whenever the text has an accent, because the body is built twice and comes out differently. Build it once and use that for both:
>
> ```python
> body = json.dumps(data).encode()
> headers = sign(body)
> send(body, headers)
> ```
>
> To check it, send a request with the summary "Pas de chaleur à l'étage". Calls 15 and 17 are the ones that failed, if you want to compare.

To Dana:

> Marcus was right that it's a pattern. Requests with accents were being turned away because of how the website prepares them. I've sent your developer the fix. Until it's in, I'll check for missed ones every morning and pass them to Marcus.

## So it doesn't happen again

- **What's Wrong** now spots this by itself. It compares the calls that failed with the ones that worked.
- The API guide tells people to sign the same bytes they send.
- The test request we give new customers should have an accent in it.
