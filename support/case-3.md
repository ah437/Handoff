# Case 3: "The same job is on the calendar three times"

> Marcus has the same job on the calendar three times. The customer says she only sent it once.
> Dana

## What I checked

```sql
SELECT id, to_char(came_at, 'HH24:MI:SS') AS time, code, content_hash, body::json->>'id' AS their_id FROM service_call ORDER BY id DESC LIMIT 5;
```
```
 id |   time   | code |   content_hash   |               their_id
----+----------+------+------------------+--------------------------------------
 21 | 04:28:23 | ok   | 7ba84b63653cae20 | e0a44fa2-a67f-446f-9ace-9bfa404e5bc5
 20 | 04:28:23 | ok   | 7ba84b63653cae20 | f076312f-e422-4fd7-8930-42c5290cf4d6
 19 | 04:28:23 | ok   | 7ba84b63653cae20 | 51b32264-23c7-4276-b06b-882b0d74d207
```

`content_hash` is the request without its ID. It's the same three times, within a second, but each one has a new ID. The customer is right. She sent it once, and the website sent it three times.

## Cause

The website retries when it doesn't get a quick answer, which is good. But it makes a new ID for each try, so to us they look like three different customers with the same problem.

## What I'd send

> Hi Dana,
>
> She did send it once. The website tried three times and gave each try its own number, so we booked three visits.
>
> Marcus can keep the first one and choose **Cancel Request** on the other two. That takes them off the calendar as well.
>
> I've asked your web company to make the number once, when the form opens, and keep it for every try. After that, we'll recognise repeats and only book one.

## So it doesn't happen again

- I thought about blocking identical requests on our side. But a building can have two broken units with the same description, and quietly dropping a no-heat call is worse than booking it twice. So we warn about it instead.
- The example website does it the right way, so new customers have something to copy.
