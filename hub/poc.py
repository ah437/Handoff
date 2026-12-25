"""Runs the agreed proof-of-concept criteria against the connected sandbox and records what really happened."""
import json
import logging
import threading
import time

import httpx
from psycopg.types.json import Jsonb

from . import config, db

log = logging.getLogger("handoff.poc")


def control(path, body=None):
    r = httpx.post(f"{config.SANDBOX}/control/{path}", json=body or {}, timeout=15)
    r.raise_for_status()
    return r.json()


def scenario(kind):
    return control("scenario", {"kind": kind})


def follow(opp_id, *statuses, seconds=60):
    start = time.perf_counter()
    while time.perf_counter() - start < seconds:
        run = db.one("SELECT * FROM runs WHERE business_key = %s", (f"opp:{opp_id}",))
        if run and run["status"] in statuses:
            return run, time.perf_counter() - start
        time.sleep(0.05)
    raise AssertionError(f"Not finished after {seconds} seconds")


def copies(account_id):
    return control("count", {"account_id": account_id})


def fast_handoff(hub):
    s = scenario("clean")
    control(f"close/{s['opportunity_id']}")
    _, took = follow(s["opportunity_id"], "completed")
    assert took < 60
    return f"Finished in {took:.1f} seconds"


def duplicate_caught(hub):
    s = scenario("lookalike")
    control(f"close/{s['opportunity_id']}")
    run, _ = follow(s["opportunity_id"], "needs_review")
    return f"Stopped for a person: {run['message']}"


def missing_data(hub):
    s = scenario("no_email")
    control(f"close/{s['opportunity_id']}")
    run, _ = follow(s["opportunity_id"], "needs_data")
    return run["message"]


def survives_outage(hub):
    s = scenario("clean")
    control("fault", {"down": {"billing": 1}})
    control(f"close/{s['opportunity_id']}")
    run, took = follow(s["opportunity_id"], "completed")
    assert run["attempts"] > 1, "The outage was not hit, so this proved nothing"
    return f"Billing was down. Finished on try {run['attempts']}, after {took:.0f} seconds"


def no_second_customer(hub):
    s = scenario("clean")
    control("fault", {"drop_reply": {"billing": 1}})
    control(f"close/{s['opportunity_id']}")
    follow(s["opportunity_id"], "completed")
    n = copies(s["account_id"])
    assert n == {"billing": 1, "desk_accounts": 1, "cases": 1}, f"Found {n}"
    return "Billing's reply was lost. Still one customer, one account and one case"


def forged_refused(hub):
    r = httpx.post(f"{hub}/webhooks/crm", content=json.dumps({"opportunity_id": "006FAKE00000001"}), timeout=10,
                   headers={"X-Timestamp": str(int(time.time())), "X-Signature": "0" * 64})
    assert r.status_code == 401, f"Returned {r.status_code}"
    return "Refused with 401"


CRITERIA = [
    ("A closed deal reaches all systems in under a minute", "Dana", fast_handoff),
    ("A customer already in billing under another spelling is caught", "Priya", duplicate_caught),
    ("Missing details stop the handoff and are named", "Tom", missing_data),
    ("A handoff finishes by itself after a short outage", "Elise", survives_outage),
    ("A lost reply never creates a second customer", "Priya", no_second_customer),
    ("A forged message is refused", "Elise", forged_refused),
]


def run_all(poc_id, hub):
    results = []
    for name, owner, check in CRITERIA:
        try:
            passed, evidence = True, check(hub)
        except AssertionError as e:
            passed, evidence = False, str(e)
        except Exception as e:
            log.exception("Criterion could not run: %s", name)
            passed, evidence = False, f"Could not run ({type(e).__name__})"
        results.append({"name": name, "owner": owner, "passed": passed, "evidence": evidence})
        db.run("UPDATE poc_runs SET results = %s WHERE id = %s", (Jsonb(results), poc_id))
    db.run("UPDATE poc_runs SET status = 'finished', finished_at = now() WHERE id = %s", (poc_id,))


def start(person, hub):
    if db.one("SELECT 1 FROM poc_runs WHERE status = 'running' AND created_at > now() - interval '5 minutes'"):
        return
    poc_id = db.one("INSERT INTO poc_runs (started_by) VALUES (%s) RETURNING id", (person,))["id"]
    threading.Thread(target=run_all, args=(poc_id, hub), daemon=True).start()
