"""Decide whether a CRM account already exists in billing. Every point in the score has a reason."""
import re
from difflib import SequenceMatcher

from . import config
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


def score(incoming, candidate):
    """Both arguments use billing field names. Returns (0 to 1, reasons)."""
    w = config.RULES["matching"]["weights"]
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


def best(incoming, candidates):
    ranked = sorted(((*score(incoming, c), c) for c in candidates), key=lambda x: -x[0])
    if not ranked:
        return "create", 0.0, [], None
    s, reasons, c = ranked[0]
    m = config.RULES["matching"]
    # Two equally strong candidates is itself a reason to ask a person.
    tie = len(ranked) > 1 and ranked[1][0] >= m["auto_link_at"]
    verdict = "link" if s >= m["auto_link_at"] and not tie else "review" if s >= m["review_at"] else "create"
    return verdict, s, reasons, c
