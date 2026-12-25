"""Support tickets: collect the facts, suggest an article, track the response target, hand over cleanly."""
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import markdown
from psycopg.types.json import Jsonb

from . import config, db

RESPOND_HOURS = {1: 1, 2: 4, 3: 24, 4: 72}
SEVERITY = {1: "1 - Nobody can be set up", 2: "2 - Customers are waiting", 3: "3 - One customer, or a workaround exists", 4: "4 - Question"}


def _load():
    out = {}
    for f in sorted((config.ROOT / "kb").glob("*.md")):
        head, _, body = f.read_text().partition("\n\n")
        meta = dict(line.split(": ", 1) if ": " in line else (line.rstrip(":"), "") for line in head.splitlines())
        out[f.stem] = {"slug": f.stem, "title": meta["title"], "for": meta["for"], "matches": meta.get("matches", ""), "body": body,
                       "html": markdown.markdown(body, extensions=["tables"])}
    return out


ARTICLES = _load()


def suggest(message):
    return next((a for a in ARTICLES.values() if a["matches"] and message and re.search(a["matches"], message)), None)


def search(words):
    terms = re.findall(r"\w+", words.lower())
    scored = [(sum(3 * (t in a["title"].lower()) + (t in a["body"].lower()) for t in terms), a) for a in ARTICLES.values()]
    return [a for s, a in sorted(scored, key=lambda x: -x[0]) if s or not terms]


def severity_for(run):
    """A starting point. The person opening the ticket can change it."""
    if not run:
        return 4
    failing = db.one("SELECT count(*) n FROM runs WHERE status = 'failed' AND source <> 'simulated'")["n"]
    return 1 if failing >= 5 else 2 if run["status"] == "failed" else 3


def diagnose(run_id):
    """What an engineer needs, without names, addresses or contact details."""
    run = db.one("SELECT * FROM runs WHERE id = %s", (run_id,))
    steps = db.all("SELECT name, status, calls, created_at FROM steps WHERE run_id = %s ORDER BY id", (run_id,))
    last = next((s for s in reversed(steps) if s["status"] != "ok"), steps[-1] if steps else None)
    calls = [{"system": c["system"], "request": c["request"], "status": c["status"]} for c in (last["calls"] if last else [])]
    return {"run": run_id, "status": run["status"], "message": safe_message(run["message"]), "attempts": run["attempts"],
            "crm_account": run["crm_account_id"], "finished_steps": run["context"].get("done", []), "stopped_at": last["name"] if last else None,
            "calls": calls, "first_seen": run["created_at"].isoformat(), "last_step_at": last["created_at"].isoformat() if last else None}


def safe_message(message):
    """Keep the error, drop quoted replies and names that may contain customer details."""
    if not message:
        return ""
    if message.startswith("Looks like"):
        return "Possible duplicate"
    return re.sub(r"[\w.+-]+@[\w.-]+", "[email]", re.sub(r"(\(HTTP \d+\)):.*", r"\1", message, flags=re.S))


def open_ticket(person, title, severity, run_id=None):
    run = db.one("SELECT * FROM runs WHERE id = %s", (run_id,)) if run_id else None
    article = suggest(run["message"]) if run else None
    t = db.one("INSERT INTO tickets (run_id, title, severity, article, diagnostics, opened_by, respond_by) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
               (run_id, title, severity, article["slug"] if article else None, Jsonb(diagnose(run_id) if run else {}), person,
                datetime.now(timezone.utc) + timedelta(hours=RESPOND_HOURS[severity])))
    return t["id"]


def note(ticket_id, kind, body, author):
    db.run("INSERT INTO ticket_notes (ticket_id, kind, body, author) VALUES (%s,%s,%s,%s)", (ticket_id, kind, body, author))
    if kind == "reply":
        db.run("UPDATE tickets SET responded_at = coalesce(responded_at, now()), status = CASE WHEN status = 'open' THEN 'waiting' ELSE status END WHERE id = %s", (ticket_id,))


def close(ticket_id, root_cause, resolution, author):
    n = db.run("UPDATE tickets SET status = 'closed', root_cause = %s, resolution = %s, closed_at = now(), responded_at = coalesce(responded_at, now()) "
               "WHERE id = %s AND status <> 'closed'", (root_cause, resolution, ticket_id))
    if n:
        note(ticket_id, "status", f"Closed. Cause: {root_cause}", author)
    return n


def bug_report(t):
    d = t["diagnostics"]
    calls = "\n".join(f"- {c['system']}: `{c['request']}` returned {c['status']}" for c in d.get("calls", [])) or "- None recorded"
    return f"""**{t['title']}**

Severity: {SEVERITY[t['severity']]}
Customers affected: handoff {d.get('run', 'not linked')} (CRM account {d.get('crm_account', 'unknown')})

**What happened**
Stopped at "{d.get('stopped_at')}" after {d.get('attempts', 0)} attempts.
Message: {d.get('message') or 'none'}

**Calls in that step**
{calls}

**Already finished:** {', '.join(d.get('finished_steps', [])) or 'nothing'}

**Expected:** the step finishes, or the message says what a person should fix.
**First seen:** {d.get('first_seen', t['created_at'].isoformat())}

Customer details are left out on purpose. Look them up by CRM account."""


def report(days=28):
    return db.one("""SELECT count(*) total, count(*) FILTER (WHERE status <> 'closed') still_open,
        count(*) FILTER (WHERE status <> 'closed' AND responded_at IS NULL AND respond_by < now()) overdue,
        count(*) FILTER (WHERE responded_at <= respond_by) on_time, count(*) FILTER (WHERE responded_at IS NOT NULL) answered
        FROM tickets WHERE created_at > now() - %s * interval '1 day'""", (days,))
