"""Picks up due runs from PostgreSQL and carries out their steps."""
import logging
import random
import threading
import time

from psycopg.types.json import Jsonb

from . import config, db
from .errors import NeedsData, NeedsReview, Rejected, Temporary
from .workflow import CONNECTORS, STEPS

log = logging.getLogger("handoff.worker")


def enqueue(business_key, kind, source, payload):
    """Returns the new run ID, or None if this event was already received."""
    row = db.one("INSERT INTO runs (business_key, kind, source, payload) VALUES (%s,%s,%s,%s) "
                 "ON CONFLICT (business_key) DO NOTHING RETURNING id", (business_key, kind, source, Jsonb(payload)))
    return row and row["id"]


def claim():
    return db.one("""UPDATE runs SET status = 'running', attempts = attempts + 1 WHERE id = (
        SELECT id FROM runs WHERE status IN ('queued', 'waiting_retry') AND next_attempt_at <= now()
        ORDER BY next_attempt_at, id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *""")


def finish(run_id, status, message=None):
    db.run("UPDATE runs SET status = %s, message = %s, finished_at = CASE WHEN %s = 'completed' THEN now() END WHERE id = %s",
           (status, message, status, run_id))


def requeue(run_id):
    """Start again from the first unfinished step, with a fresh set of attempts."""
    return db.run("UPDATE runs SET status = 'queued', attempts = 0, next_attempt_at = now(), message = NULL "
                  "WHERE id = %s AND status IN ('failed', 'needs_data', 'needs_review', 'waiting_retry')", (run_id,))


def wait_seconds(attempt, retry_after=None):
    wait = config.RETRY_BASE_SECONDS * 2 ** (attempt - 1)
    wait = min(max(wait, retry_after or 0), config.RULES["retry"]["max_wait_seconds"])
    return wait * random.uniform(1, 1.2)  # spread retries out so they don't all land together


def execute(run):
    ctx = run["context"]
    done = ctx.setdefault("done", [])
    for name, step in STEPS[run["kind"]]:
        if name in done:
            continue
        for c in CONNECTORS:
            c.calls = []
        started, status, outcome = time.perf_counter(), "ok", None
        try:
            result, summary = step(run, ctx)
        except (NeedsData, NeedsReview) as e:
            status, summary, outcome = "waiting", str(e), ("needs_data" if isinstance(e, NeedsData) else "needs_review", str(e))
        except Temporary as e:
            status, summary = "error", str(e)
            limit = config.RULES["retry"]["max_attempts"]
            outcome = ("failed", f"{e}. Gave up after {limit} tries.") if run["attempts"] >= limit else ("waiting_retry", f"{e}. Will try again.")
            if outcome[0] == "waiting_retry":
                db.run("UPDATE runs SET next_attempt_at = now() + %s * interval '1 second' WHERE id = %s",
                       (wait_seconds(run["attempts"], e.retry_after), run["id"]))
        except Rejected as e:
            status, summary, outcome = "error", str(e), ("failed", str(e))
        except Exception as e:  # a bug must not stop the worker or hide the run
            log.exception("Run %s failed in step %s", run["id"], name)
            status, summary = "error", f"Unexpected error: {type(e).__name__}"
            outcome = ("failed", summary + ". See the service log.")
        calls = [call for c in CONNECTORS for call in c.calls]
        db.run("INSERT INTO steps (run_id, name, status, summary, calls, duration_ms) VALUES (%s,%s,%s,%s,%s,%s)",
               (run["id"], name, status, summary, Jsonb(calls), round((time.perf_counter() - started) * 1000)))
        if outcome:
            return finish(run["id"], *outcome)
        ctx.update(result)
        done.append(name)
        db.run("UPDATE runs SET context = %s WHERE id = %s", (Jsonb(ctx), run["id"]))
    finish(run["id"], "completed")


def loop(stop: threading.Event):
    # Anything still marked running was cut off by a restart. Every step is safe to repeat.
    db.run("UPDATE runs SET status = 'queued' WHERE status = 'running'")
    while not stop.is_set():
        try:
            run = claim()
            if run:
                execute(run)
                continue
        except Exception:
            log.exception("Worker problem, continuing")
        stop.wait(config.WORKER_POLL_SECONDS)
