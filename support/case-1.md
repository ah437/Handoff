# Case 1: "The website form stopped working last night"

> The website form stopped working last night. We didn't change anything.
> Dana

## What I checked

Requests are arriving, so it isn't the network. All of them are refused for the same reason.

```sql
SELECT id, to_char(came_at, 'HH24:MI:SS') AS time, status, code, clock_off FROM service_call ORDER BY id DESC LIMIT 5;
```
```
 id |   time   | status | code  | clock_off
----+----------+--------+-------+-----------
 13 | 04:28:20 |    401 | clock |      -540
 12 | 04:28:20 |    401 | clock |      -540
 11 | 04:28:20 |    401 | clock |      -540
```

`clock_off` is how far their time is from ours. It's exactly 540 seconds behind on every call, so it's a wrong clock and not a slow connection. The signature is checked before the clock, so the key must be right.

## Cause

Their web server's clock is nine minutes slow. We refuse anything more than five minutes off, so an old request can't be captured and sent again later.

## What I'd send

> Hi Dana,
>
> Your website is still sending requests, but the clock on its server is nine minutes slow. We turn away requests with the wrong time, because an old time can mean someone is replaying a copy.
>
> Could you forward this to your web company? They need to turn on automatic time (NTP) on the server. It should take a few minutes, and you don't need to change anything on your side.
>
> Three requests were turned away. I have what was in them, so I'll pass them to Marcus now so nobody is left waiting. Once the clock is fixed, I'll send a test and let you know.

## So it doesn't happen again

- The error message already says how far off the clock is. Their site only showed "please call the office", so I'd ask the web company to log our message.
- I wouldn't raise the five-minute limit. That hides the problem and makes the signature weaker.
