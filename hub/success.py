"""Adoption, customer health and value delivered. Every number comes from recorded activity.

Each function takes the date to look from, so the same code draws the weekly trend.
"""
from datetime import datetime, timedelta, timezone

from . import config, db

H = config.HEALTH


def now():
    return datetime.now(timezone.utc)


def operations(at, days=None):
    start = at - timedelta(days=days or H["window_days"])
    r = db.one("""SELECT count(*) started,
            count(*) FILTER (WHERE finished_at <= %(at)s) done,
            count(*) FILTER (WHERE status = 'failed' AND finished_at IS NULL) failed,
            count(*) FILTER (WHERE finished_at <= %(at)s AND finished_at - created_at <= %(ready)s * interval '1 hour') on_time,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM finished_at - created_at)) FILTER (WHERE finished_at <= %(at)s) median_seconds,
            count(*) FILTER (WHERE EXISTS (SELECT 1 FROM reviews v WHERE v.run_id = runs.id AND v.decision = 'link')) duplicates_stopped
        FROM runs WHERE kind = 'onboarding' AND created_at > %(start)s AND created_at <= %(at)s""",
               {"at": at, "start": start, "ready": H["ready_within_hours"]})
    oldest = db.one("SELECT min(created_at) t FROM runs WHERE kind = 'onboarding' AND created_at <= %(at)s AND (finished_at IS NULL OR finished_at > %(at)s)", {"at": at})["t"]
    r["oldest_open_hours"] = (at - oldest).total_seconds() / 3600 if oldest else 0
    return r


def adoption(at):
    """One row per team that should be using the product."""
    recent = at - timedelta(days=H["active_within_days"])
    rows = {r["role"]: r for r in db.all("""SELECT role, max(created_at) last_seen, count(DISTINCT person) FILTER (WHERE created_at > %(recent)s) people,
        count(*) FILTER (WHERE created_at > %(recent)s) actions FROM activity WHERE created_at <= %(at)s GROUP BY role""", {"at": at, "recent": recent})}
    out = []
    for role, job in H["expected_teams"].items():
        r = rows.get(role)
        out.append({"role": role, "team": config.ROLES["team_names"][role], "job": job, "last_seen": r["last_seen"] if r else None,
                    "people": r["people"] if r else 0, "actions": r["actions"] if r else 0, "active": bool(r and r["people"])})
    return out


def health(at=None):
    at = at or now()
    ops, teams, w = operations(at), adoption(at), H["weights"]
    support = db.one("""SELECT count(*) FILTER (WHERE closed_at IS NULL OR closed_at > %(at)s) open,
        count(*) FILTER (WHERE severity <= 2 AND (closed_at IS NULL OR closed_at > %(at)s)) urgent,
        count(*) FILTER (WHERE respond_by < %(at)s AND (responded_at IS NULL OR responded_at > %(at)s)) overdue FROM tickets WHERE created_at <= %(at)s""", {"at": at})
    if not ops["started"]:
        return {"score": None, "status": "none", "parts": [], "ops": ops, "teams": teams, "support": support}
    limit = H["oldest_open_item_hours"]
    active = sum(t["active"] for t in teams)
    share = {
        "reliability": 1 - ops["failed"] / ops["started"],
        "speed": ops["on_time"] / ops["done"] if ops["done"] else 0,
        # Full marks up to the limit, then down to zero at four times the limit.
        "backlog": max(0, min(1, 1 - (ops["oldest_open_hours"] - limit) / (3 * limit))),
        "adoption": active / len(teams),
        "support": max(0, 1 - .5 * support["overdue"] - .25 * support["urgent"])}
    why = {
        "reliability": f"{ops['failed']} of {ops['started']} handoffs are failed",
        "speed": f"{ops['on_time']} of {ops['done']} finished within {H['ready_within_hours']} hours",
        "backlog": f"Oldest open customer has waited {ops['oldest_open_hours']:.0f} hours" if ops["oldest_open_hours"] else "Nothing is waiting",
        "adoption": f"{active} of {len(teams)} teams used it in the last {H['active_within_days']} days",
        "support": f"{support['urgent']} urgent tickets open, {support['overdue']} past their response target"}
    parts = [{"name": k.capitalize(), "points": round(w[k] * share[k], 1), "out_of": w[k], "why": why[k]} for k in w]
    score = round(sum(p["points"] for p in parts))
    status = "healthy" if score >= H["healthy_at"] else "watch" if score >= H["watch_at"] else "at_risk"
    if status == "healthy" and any(p["points"] < p["out_of"] / 2 for p in parts):
        status = "watch"  # a good total must not hide one part that is failing
    return {"score": score, "status": status, "parts": parts, "ops": ops, "teams": teams, "support": support}


def trend(weeks=8):
    out = []
    for i in range(weeks - 1, -1, -1):
        at = now() - timedelta(weeks=i)
        out.append({"date": at, "score": health(at)["score"]})
    return out


def actions(h):
    """Plain next steps, most urgent first. Each names an owner and says why."""
    out = []
    quiet = {t["role"]: t for t in h["teams"] if not t["active"]}
    if h["support"]["overdue"]:
        out.append(("Answer the overdue tickets today", "You", f"{h['support']['overdue']} are past their response target."))
    if h["ops"]["oldest_open_hours"] > H["oldest_open_item_hours"]:
        waiting = db.one("SELECT count(*) n FROM reviews WHERE decision IS NULL")["n"]
        if waiting and "billing" in quiet:
            out.append(("Call the billing manager and clear the duplicate reviews together", "You and billing", f"{waiting} are waiting and billing hasn't used the console this week. One cause probably explains both."))
        else:
            out.append(("Clear the oldest waiting customers", "Billing and sales", f"One has waited {h['ops']['oldest_open_hours']:.0f} hours."))
    elif "billing" in quiet:
        out.append(("Check in with billing", "You", "No activity this week. If there is nothing to review, that is fine. Ask rather than assume."))
    for role in ("service", "sales", "it"):
        if role in quiet:
            never = quiet[role]["last_seen"] is None
            out.append((f"{'Train' if never else 'Check in with'} {quiet[role]['team']}", "You", "Nobody from this team has ever signed in." if never else "No activity this week."))
    needs = db.one("SELECT count(*) n FROM runs WHERE kind = 'onboarding' AND status = 'needs_data' AND created_at > now() - interval '28 days'")["n"]
    if h["ops"]["started"] and needs / h["ops"]["started"] > .1:
        out.append(("Make the missing CRM fields required at closing", "Sales operations", f"{needs} customers stopped for missing details in four weeks."))
    return out


def value(days=28, at=None):
    """Measured counts, multiplied by the assumed minutes from the business case."""
    at = at or now()
    ops, b = operations(at, days), config.BUSINESS
    saved = max(0, b["manual_minutes_per_contract"] - b["scenarios"]["expected"]["minutes_left_per_contract"])
    promised = b["contracts_per_month"] * 12 / 365 * days
    return {"days": days, "done": ops["done"], "duplicates_stopped": ops["duplicates_stopped"], "median_seconds": ops["median_seconds"],
            "hours": ops["done"] * saved / 60, "money": ops["done"] * saved / 60 * b["loaded_hourly_cost"], "minutes_each": saved,
            "planned_volume": promised, "volume_share": ops["done"] / promised if promised else 0}


def has_simulated():
    return db.one("SELECT EXISTS (SELECT 1 FROM runs WHERE source = 'simulated') x")["x"]
