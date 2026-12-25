"""Go-live readiness: connection checks, a customer data check, and sign-offs."""
import csv
import io
import re

from . import config, db, matching
from .errors import Rejected, Temporary
from .mapping import postal
from .workflow import billing, crm, desk

SIGNOFFS = {
    "mapping": ("Field mapping agreed", "Priya and Marcus"), "uat": ("Acceptance scripts passed by the people who will use it", "All leads"),
    "training": ("Billing and service desk trained", "Priya and Tom"), "watch": ("Someone named to watch the console each day", "Elise"),
    "fallback": ("Manual process kept ready for two weeks", "Dana")}
COLUMNS = ["name", "street", "city", "postal_code", "phone", "email"]
MAX_ROWS = 5000


def _check(name, fn, fix):
    try:
        detail = fn()
        return {"name": name, "ok": True, "detail": detail}
    except (Rejected, Temporary, AssertionError) as e:
        return {"name": name, "ok": False, "detail": str(e)[:300], "fix": fix}


def preflight():
    def crm_login():
        crm.token(force=True)
        return "Signed in and received a token"

    def crm_fields():
        need = ["Billing_Customer_Id__c", "Service_Account_Id__c", "Onboarding_Case__c", "Onboarding_Status__c"]
        fields = {f["name"]: f for f in crm.call("GET", f"{crm.data}/sobjects/Account/describe").json()["fields"]}
        gone = [f for f in need if f not in fields]
        locked = [f for f in need if f in fields and not fields[f]["updateable"]]
        assert not gone, "Missing on Account: " + ", ".join(gone)
        assert not locked, "Can't write to: " + ", ".join(locked)
        return "All four fields exist and can be written"

    def desk_tables():
        for t in ("customer_account", "customer_contact", "sn_customerservice_case"):
            desk.call("GET", f"/api/now/table/{t}", params={"sysparm_limit": 1})
        return "Can read accounts, contacts and cases"

    def billing_search():
        billing.search(name="zzz")
        return "Key accepted and search works"

    def secrets_changed():
        assert not (config.WEBHOOK_SECRET.startswith("sandbox-") or config.SESSION_SECRET.startswith("sandbox-") or config.CONSOLE_PASSWORD == "handoff-demo"), \
            "Still using the sandbox secrets"
        return "Sandbox secrets have been replaced"

    def https():
        assert config.HTTPS_ONLY, "Session cookies can travel over plain HTTP"
        return "Session cookies need HTTPS"

    return [_check("CRM sign-in", crm_login, "Check CRM_CLIENT_ID, CRM_CLIENT_SECRET and the run-as user."),
            _check("CRM fields", crm_fields, "Add the fields, then give the integration user edit access."),
            _check("Service desk tables", desk_tables, "Check the OAuth client and the roles of its user."),
            _check("Billing search", billing_search, "Check BILLING_API_KEY and that billing is running."),
            _check("Secrets replaced", secrets_changed, "Set new values for WEBHOOK_SECRET, SESSION_SECRET and CONSOLE_PASSWORD."),
            _check("HTTPS required", https, "Put the hub behind HTTPS and set HTTPS_ONLY=true.")]


def check_file(raw: bytes, rules):
    """Look for problems in a customer list before go-live. Changes nothing."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Save the file as CSV UTF-8 and try again.")
    reader = csv.DictReader(io.StringIO(text))
    lost = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if lost:
        raise ValueError("Missing columns: " + ", ".join(lost))
    rows = []
    for r in reader:
        if len(rows) >= MAX_ROWS:
            raise ValueError(f"The limit is {MAX_ROWS} rows. Split the file.")
        rows.append({c: (r.get(c) or "").strip() for c in COLUMNS})
    if not rows:
        raise ValueError("The file has no customers in it.")
    existing = billing.search(name="")
    issues, seen, linked, ready = [], [], 0, 0
    for line, r in enumerate(rows, 2):
        found = [f"No {c.replace('_', ' ')}" for c in ("name", "street", "city", "postal_code", "email") if not r[c]]
        if r["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", r["email"]):
            found.append("Email address looks wrong")
        shape = {"companyName": r["name"] or "?", "postalCode": postal(r["postal_code"]), "phone": r["phone"], "billingEmail": r["email"], "id": f"row {line}"}
        if r["name"]:
            # Only compare rows sharing a postal code or first letters, so large files stay quick.
            head = matching.clean_name(r["name"])[:3]
            near = [s for s in seen if s["postalCode"] == shape["postalCode"] or matching.clean_name(s["companyName"])[:3] == head]
            verdict, score, _, twin = matching.best(shape, near, rules)
            if verdict != "create":
                found.append(f"Looks like {twin['id']}, {twin['companyName']} ({score:.0%})")
            verdict, score, _, twin = matching.best(shape, existing, rules)
            if verdict == "link":
                linked += 1
            elif verdict == "review":
                found.append(f"May already be billing customer {twin['id']}, {twin['companyName']} ({score:.0%})")
            seen.append(shape)
        if found:
            issues.append({"line": line, "name": r["name"] or "(blank)", "issues": found})
        else:
            ready += 1
    return {"rows": len(rows), "ready": ready, "already_in_billing": linked, "issues": issues}


def readiness():
    last = db.one("SELECT * FROM preflight_runs ORDER BY id DESC LIMIT 1")
    proof = db.one("SELECT * FROM poc_runs WHERE status = 'finished' ORDER BY id DESC LIMIT 1")
    signed = {r["item"]: r for r in db.all("SELECT * FROM signoffs")}
    blockers = []
    if not last:
        blockers.append("Run the connection checks")
    else:
        blockers += [c["name"] + ": " + c["detail"] for c in last["results"] if not c["ok"]]
    if not proof or not all(r["passed"] for r in proof["results"]):
        blockers.append("Pass every proof-of-concept criterion")
    blockers += [f"{label} ({owner})" for k, (label, owner) in SIGNOFFS.items() if k not in signed]
    failed = db.one("SELECT count(*) n FROM runs WHERE status = 'failed' AND source <> 'simulated'")["n"]
    if failed:
        blockers.append(f"{failed} failed handoffs are still open")
    return {"preflight": last, "poc": proof, "signed": signed, "blockers": blockers}
