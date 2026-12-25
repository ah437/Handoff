"""Turn discovery answers into a recommendation, a business case and proof-of-concept criteria.

The rules are written down so a customer can argue with them.
"""
from pydantic import BaseModel, Field

from . import config


class Answers(BaseModel):
    company: str = Field(min_length=1, max_length=120)
    contracts_per_month: int = Field(ge=1, le=20000)
    minutes_per_contract: float = Field(ge=1, le=600)
    rework_percent: float = Field(ge=0, le=100)
    rework_minutes: float = Field(ge=0, le=600)
    hourly_cost: float = Field(gt=0, le=500)
    days_to_first_contact: float = Field(ge=0, le=60)
    systems: int = Field(ge=1, le=20)
    crm_api: bool = False
    billing_api: bool = False
    desk_api: bool = False
    duplicates_hurt: bool = False
    has_it_owner: bool = False
    needs_sso: bool = False
    parent_child_accounts: bool = False


def business_case(a: Answers):
    b, year = config.BUSINESS, a.contracts_per_month * 12

    def hours(minutes, rework):
        return year * (minutes + rework * a.rework_minutes) / 60

    before = hours(a.minutes_per_contract, a.rework_percent / 100)
    out = []
    for name, s in b["scenarios"].items():
        # Never assume the new process is slower than today's or has more rework than today's.
        after = hours(min(s["minutes_left_per_contract"], a.minutes_per_contract), min(s["rework_rate_after"], a.rework_percent / 100))
        value = (before - after) * a.hourly_cost
        net, build = value - s["yearly_run_cost"], s["build_hours"] * b["build_hourly_rate"]
        out.append({"name": name, "hours_saved": before - after, "value": value, "run_cost": s["yearly_run_cost"], "net": net, "build": build,
                    "payback_months": build / net * 12 if net > 0 else None, "three_year": 3 * net - build})
    return {"hours_today": before, "cost_today": before * a.hourly_cost, "scenarios": out}


def recommend(a: Answers):
    """Returns (verdict, headline, reasons). Can say no."""
    case = business_case(a)["scenarios"]
    missing = [n for n, ok in (("CRM", a.crm_api), ("billing", a.billing_api), ("service desk", a.desk_api)) if not ok]
    if missing:
        return "not_ready", "Not ready for a proof of concept yet", [
            f"No usable API confirmed for: {', '.join(missing)}. Find out before promising anything.",
            "A file export could work as a stopgap, but the business case would need to be redone."]
    if a.contracts_per_month < 10 or case[1]["payback_months"] is None or case[1]["payback_months"] > 36:
        return "too_small", "A custom integration probably isn't worth it", [
            f"At {a.contracts_per_month} contracts a month, the expected case does not pay back within three years.",
            "Fix the handover form and agree who owns each step first. That is nearly free."]
    if not a.duplicates_hurt and a.systems <= 2:
        return "simpler_tool", "Look at a no-code tool first", [
            "Two systems and no duplicate problem is what tools like Zapier and Make do well.",
            "Come back to this if you need a person to approve steps, or a third system."]
    reasons = [f"{a.systems} systems and {a.contracts_per_month} contracts a month is enough volume to be worth automating."]
    if a.duplicates_hurt:
        reasons.append("Duplicates need a person's decision partway through, which simple automation tools handle poorly.")
    if not a.has_it_owner:
        return "fit_with_risk", "Good fit, with one condition", reasons + ["Nobody in IT owns this yet. Name an owner before go-live, or buy a managed service instead."]
    return "good_fit", "Good fit. Propose a two-week proof of concept", reasons


def risks(a: Answers):
    out = []
    if a.parent_child_accounts:
        out.append(("Parent and child accounts", "Out of scope for the proof of concept. Agree how billing treats them in week 1."))
    if a.needs_sso:
        out.append(("Single sign-on", "Supported through OpenID Connect. Their identity team must register the app, which can take weeks."))
    if a.rework_percent > 20:
        out.append(("Poor source data", "Automating bad records moves the mess faster. Run the data check before go-live."))
    if a.contracts_per_month > 2000:
        out.append(("Volume", "The hub uses one worker. Load-test before committing to this volume."))
    out.append(("People keep using the old process", "Switch the email process off two weeks after go-live, with the VP's backing."))
    return out


def poc_criteria(a: Answers):
    out = ["A closed deal reaches billing and the service desk in under a minute",
           "A deal with missing details stops and says what is missing", "A handoff finishes by itself after a short outage",
           "A repeated or lost message never creates a second customer", "A forged message is refused"]
    if a.duplicates_hurt:
        out.insert(1, "A customer already in billing under another spelling is caught")
    return out
