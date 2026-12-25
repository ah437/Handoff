"""Decide whether a CRM account already exists in billing. Every point in the score has a reason."""
import re
from difflib import SequenceMatcher

from . import config, db
from .mapping import postal

SUFFIXES = {"inc", "incorporated", "ltd", "limited", "llc", "corp", "corporation", "co", "company", "ltee"}
SPELLINGS = {"harbour": "harbor", "centre": "center"}
FREE_MAIL = {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com"}


def clean_name(name):
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("&", " and ")).split()
    return " ".join(SPELLINGS.get(w, w) for w in words if w not in SUFFIXES)


def digits(phone):
    return re.sub(r"\D", "", phone or "")[-10:]


def domain(email):
    d = (email or "").lower().rpartition("@")[2]
    return "" if d in FREE_MAIL else d


def score(incoming, candidate, rules=None):
    """Both arguments use billing field names. Returns (0 to 1, reasons)."""
    w = (rules or config.RULES["matching"])["weights"]
    name = SequenceMatcher(None, clean_name(incoming["companyName"]), clean_name(candidate["companyName"])).ratio()
    same_postal = bool(postal(incoming["postalCode"])) and postal(incoming["postalCode"]) == postal(candidate["postalCode"])
    same_phone = bool(digits(incoming["phone"])) and digits(incoming["phone"]) == digits(candidate["phone"])
    same_domain = bool(domain(incoming["billingEmail"])) and domain(incoming["billingEmail"]) == domain(candidate["billingEmail"])
    total = w["name"] * name + w["postal_code"] * same_postal + w["phone_or_domain"] * (same_phone or same_domain)
    return round(total, 3), [
        f"Names are {name:.0%} alike after removing suffixes such as Ltd",
        "Same postal code" if same_postal else "Different postal code",
        "Same phone number" if same_phone else "Same email domain" if same_domain else "Phone and email domain both differ",
    ]


def best(incoming, candidates, rules=None):
    ranked = sorted(((*score(incoming, c, rules), c) for c in candidates), key=lambda x: -x[0])
    if not ranked:
        return "create", 0.0, [], None
    s, reasons, c = ranked[0]
    m = rules or config.RULES["matching"]
    # Two equally strong candidates is itself a reason to ask a person.
    tie = len(ranked) > 1 and ranked[1][0] >= m["auto_link_at"]
    verdict = "link" if s >= m["auto_link_at"] and not tie else "review" if s >= m["review_at"] else "create"
    return verdict, s, reasons, c


def current_rules():
    """The cut-offs last saved in the console, or the ones in config/rules.json."""
    base = config.RULES["matching"]
    saved = db.one("SELECT * FROM rule_versions ORDER BY id DESC LIMIT 1")
    return {**base, "auto_link_at": float(saved["auto_link_at"]), "review_at": float(saved["review_at"])} if saved else base


def try_rules(auto_link_at, review_at):
    """Replay past pairs with new cut-offs. Shows what would change, and anything a reviewer had decided differently."""
    rules = {**config.RULES["matching"], "auto_link_at": auto_link_at, "review_at": review_at}
    out = []
    for r in db.all("SELECT m.*, v.decision FROM match_log m LEFT JOIN reviews v USING (run_id) WHERE m.candidate IS NOT NULL ORDER BY m.run_id DESC LIMIT 500"):
        now = best(r["incoming"], [r["candidate"]], rules)[0]
        clash = (now == "link" and r["decision"] == "create") or (now == "create" and r["decision"] == "link")
        if now != r["verdict"] or clash:
            out.append({"incoming": r["incoming"]["companyName"], "candidate": r["candidate"]["companyName"], "score": float(r["score"]),
                        "before": r["verdict"], "after": now, "person_said": r["decision"], "clash": clash})
    return out
