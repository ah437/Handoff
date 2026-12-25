"""The handoff itself: a list of steps. Finished steps are saved in the run's context and skipped on retry."""
from datetime import datetime

from psycopg.types.json import Jsonb

from . import config, db, mapping, matching
from .connectors import CRM, Billing, ServiceDesk
from .errors import NeedsData, NeedsReview

crm, desk, billing = CRM(config.CRM_URL), ServiceDesk(config.DESK_URL), Billing(config.BILLING_URL)
CONNECTORS = (crm, desk, billing)


def link_for(account_id):
    return db.one("SELECT * FROM links WHERE crm_account_id = %s", (account_id,)) or {}


def save_link(account_id, **fields):
    for column, value in fields.items():  # column names come from this file, never from input
        db.run(f"INSERT INTO links (crm_account_id, {column}) VALUES (%s, %s) "
               f"ON CONFLICT (crm_account_id) DO UPDATE SET {column} = excluded.{column}", (account_id, value))


def read_crm(run, ctx):
    opp = crm.get("Opportunity", run["payload"]["opportunity_id"])
    if opp["StageName"] != "Closed Won":
        raise NeedsData(f"The opportunity is now '{opp['StageName']}', not Closed Won")
    account = crm.get("Account", opp["AccountId"])
    contacts = crm.query("SELECT Id, FirstName, LastName, Email, Phone FROM Contact "
                         f"WHERE AccountId = '{opp['AccountId']}' ORDER BY CreatedDate LIMIT 1")
    db.run("UPDATE runs SET account_name = %s, crm_account_id = %s WHERE id = %s", (account["Name"], account["Id"], run["id"]))
    missing = mapping.missing_fields(account, contacts[0] if contacts else None)
    if missing:
        crm.update("Account", account["Id"], {"Onboarding_Status__c": "Needs data: " + ", ".join(missing)})
        raise NeedsData("Missing in the CRM: " + ", ".join(missing))
    return {"account": account, "contact": contacts[0], "opportunity": opp}, "Read account, contact and opportunity. All required fields are filled in."


def match_billing(run, ctx):
    account_id = ctx["account"]["Id"]
    known = link_for(account_id).get("billing_id")
    if known:
        return {"billing_id": known}, f"Already linked to billing customer {known}"
    incoming = mapping.to_billing(ctx["account"], ctx["contact"])
    decided = db.one("SELECT * FROM reviews WHERE run_id = %s AND decision IS NOT NULL", (run["id"],))
    if decided:
        if decided["decision"] == "link":
            chosen = decided["candidate"]["id"]
            save_link(account_id, billing_id=chosen)
            return {"billing_id": chosen}, f"{decided['decided_by']} linked this to billing customer {chosen}"
        return {}, f"{decided['decided_by']} confirmed this is a new customer"
    # Search two ways: same area, or a similar first word in the name.
    found = {c["id"]: c for c in billing.search(postalCode=incoming["postalCode"])}
    for word in {incoming["companyName"].split()[0], matching.clean_name(incoming["companyName"]).split(" ")[0]}:
        found.update({c["id"]: c for c in billing.search(name=word[:4])})
    # A lost reply on an earlier try may have left our own record behind. That is not a duplicate.
    ours = next((c for c in found.values() if c["externalRef"] == account_id), None)
    if ours:
        save_link(account_id, billing_id=ours["id"])
        return {"billing_id": ours["id"]}, f"Found billing customer {ours['id']}, created for this account earlier"
    verdict, score, reasons, candidate = matching.best(incoming, list(found.values()), matching.current_rules())
    db.run("INSERT INTO match_log (run_id, incoming, candidate, score, verdict) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (run_id) DO UPDATE "
           "SET candidate = excluded.candidate, score = excluded.score, verdict = excluded.verdict",
           (run["id"], Jsonb(incoming), Jsonb(candidate) if candidate else None, score, verdict))
    if verdict == "link":
        save_link(account_id, billing_id=candidate["id"])
        return {"billing_id": candidate["id"]}, f"Linked to existing billing customer {candidate['id']} (match {score:.0%})"
    if verdict == "review":
        db.run("INSERT INTO reviews (run_id, incoming, candidate, score, reasons) VALUES (%s,%s,%s,%s,%s) "
               "ON CONFLICT (run_id) DO NOTHING",
               (run["id"], Jsonb(incoming), Jsonb(candidate), score,
                Jsonb(reasons)))
        raise NeedsReview(f"Looks like {candidate['companyName']} ({candidate['id']}), {score:.0%} match")
    return {}, "No similar customer in billing"


def create_billing(run, ctx):
    if ctx.get("billing_id"):
        return {}, "Not needed. Using the existing customer."
    customer, new = billing.create(mapping.to_billing(ctx["account"], ctx["contact"]))
    save_link(ctx["account"]["Id"], billing_id=customer["id"])
    return {"billing_id": customer["id"]}, f"{'Created' if new else 'Found'} billing customer {customer['id']}"


def create_desk_account(run, ctx):
    account, new = desk.find_or_create("customer_account", "u_crm_id", ctx["account"]["Id"], mapping.to_desk_account(ctx["account"]))
    contact, _ = desk.find_or_create("customer_contact", "u_crm_id", ctx["contact"]["Id"], mapping.to_desk_contact(ctx["contact"], account["sys_id"]))
    save_link(ctx["account"]["Id"], desk_account_id=account["sys_id"])
    return {"desk_account_id": account["sys_id"], "desk_contact_id": contact["sys_id"]}, f"{'Created' if new else 'Found'} the service desk account and contact"


def open_case(run, ctx):
    fields = mapping.to_case(ctx["account"], ctx["opportunity"], ctx["billing_id"], ctx["desk_account_id"], ctx["desk_contact_id"])
    case, new = desk.find_or_create("sn_customerservice_case", "correlation_id", ctx["opportunity"]["Id"], fields)
    return {"case_number": case["number"]}, f"{'Opened' if new else 'Found'} case {case['number']}"


def update_crm(run, ctx):
    crm.update("Account", ctx["account"]["Id"], {
        "Billing_Customer_Id__c": ctx["billing_id"], "Service_Account_Id__c": ctx["desk_account_id"],
        "Onboarding_Case__c": ctx["case_number"], "Onboarding_Status__c": "Case opened"})
    return {}, "Wrote the billing number, case number and status back to the CRM"


def apply_case_update(run, ctx):
    p = run["payload"]
    status = config.RULES["case_status_to_crm"].get(str(p["state"]))
    if not status:
        return {}, f"Case state {p['state']} has no CRM status, so nothing changed"
    case = desk.find("sn_customerservice_case", "number", p["case_number"])
    account = desk.find("customer_account", "sys_id", case["account"]) if case else None
    if not account:
        raise NeedsData(f"Case {p['case_number']} is not linked to an account from this hub")
    crm_id = account["u_crm_id"]
    db.run("UPDATE runs SET account_name = %s, crm_account_id = %s WHERE id = %s", (account["name"], crm_id, run["id"]))
    link = link_for(crm_id)
    if link.get("last_case_update") and link["last_case_update"] > datetime.fromisoformat(p["updated_at"]):
        return {}, "Ignored. A newer case update was already applied."
    crm.update("Account", crm_id, {"Onboarding_Status__c": status})
    save_link(crm_id, last_case_update=p["updated_at"])
    return {}, f"Case {p['case_number']} moved. CRM status is now '{status}'."


STEPS = {
    "onboarding": [("Check CRM record", read_crm), ("Look for duplicates", match_billing), ("Create billing customer", create_billing),
                   ("Create service desk account", create_desk_account), ("Open onboarding case", open_case), ("Update CRM", update_crm)],
    "case_update": [("Update CRM status", apply_case_update)],
}
