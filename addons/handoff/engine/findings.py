"""What a customer's own files say about their business, before anything is moved.

This is for the first real conversation. "You have eleven contracts that ran out and nobody
noticed" is worth more than any feature list, as long as it's true. So every finding is a
count over their rows, with examples they can look up themselves.
"""
import datetime
from decimal import Decimal

SOON = 90       # days
OLD = 15        # years


def findings(plan, today=None):
    today = today or datetime.date.today()
    contracts, equipment, customers = (plan.seen.get(e, []) for e in ("contract", "equipment", "customer"))
    names = {r.key: r.data["name"] for r in customers}
    covered = {r.data["customer_ref"] for r in contracts if r.data["status"] == "active"}
    out = []

    def add(key, title, rows, why, examples, value=None):
        if rows:
            out.append({"key": key, "title": title, "count": len(rows), "value": None if value is None else float(value), "why": why, "examples": examples[:4]})

    def money(rows):
        return sum((r.data["value"] for r in rows), Decimal(0))

    lapsed = [r for r in contracts if r.key in plan.lapsed]
    add("lapsed", "contracts have ended, but the file still says active", lapsed, "Either the work is being done without a contract, or a renewal was missed.",
        [f"{r.key}, {names.get(r.data['customer_ref'])}, ended {r.data['end']}" for r in sorted(lapsed, key=lambda r: -r.data["value"])], money(lapsed))
    soon = sorted((r for r in contracts if r.data["status"] == "active" and r.data["end"] and (r.data["end"] - today).days <= SOON), key=lambda r: r.data["end"])
    add("ending", f"active contracts end in the next {SOON} days", soon, "Someone should be calling these customers now.",
        [f"{r.key}, {names.get(r.data['customer_ref'])}, ends {r.data['end']}" for r in soon], money(soon))
    bare = {}
    for r in equipment:
        if r.data["customer_ref"] not in covered:
            bare.setdefault(r.data["customer_ref"], []).append(r)
    add("uncovered", "customers have equipment but no active contract", list(bare), "These are people you already know, with equipment that needs service.",
        [f"{names.get(ref)}, {len(rows)} units" for ref, rows in sorted(bare.items(), key=lambda i: (-len(i[1]), i[0]))])
    old = sorted((r for r in equipment if r.data["installed"] and (today - r.data["installed"]).days > OLD * 365.25), key=lambda r: r.data["installed"])
    add("old", f"pieces of equipment are more than {OLD} years old", old, "Worth checking before they fail in July.",
        [f"{r.data['name']} at {names.get(r.data['customer_ref'])}, {r.data['installed'].year}" for r in old])
    return out
