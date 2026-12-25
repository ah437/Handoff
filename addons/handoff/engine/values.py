"""Turns one messy value into a clean one. Each function returns None when it can't be sure."""
import datetime
import re
import unicodedata
from decimal import Decimal, InvalidOperation

PROVINCES = {code: names.split("|") for code, names in {
    "ON": "ontario|ont", "QC": "quebec|que|pq", "BC": "british columbia|colombie-britannique", "AB": "alberta|alta", "MB": "manitoba|man", "SK": "saskatchewan|sask",
    "NS": "nova scotia", "NB": "new brunswick", "NL": "newfoundland|nfld|newfoundland and labrador", "PE": "prince edward island|pei",
    "NY": "new york", "MI": "michigan|mich", "OH": "ohio", "PA": "pennsylvania|penn", "VT": "vermont", "ME": "maine", "MA": "massachusetts|mass"}.items()}
CANADA = {"ON", "QC", "BC", "AB", "MB", "SK", "NS", "NB", "NL", "PE"}
MONTHS = {m: i for i, names in enumerate("jan january janv janvier|feb february fev fevr fevrier|mar march mars|apr april avr avril|may mai|jun june juin|jul july juil juillet|aug august aout|sep sept september septembre|oct october octobre|nov november novembre|dec december decembre".split("|"), 1) for m in names.split()}


def plain(text):
    """Lower case, no accents, single spaces."""
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", text).strip().lower()


def province(text):
    p = plain(text).replace(".", "").replace(",", "")
    return p.upper() if p.upper() in PROVINCES else next((code for code, names in PROVINCES.items() if p in names), None)


def postal(text):
    t = re.sub(r"[^A-Za-z0-9]", "", text).upper()
    if re.fullmatch(r"[A-Z]\d[A-Z]\d[A-Z]\d", t):
        return f"{t[:3]} {t[3:]}"
    if re.fullmatch(r"\d{4}", t):  # Excel drops the leading zero of a US zip
        return "0" + t
    if re.fullmatch(r"\d{5}", t):
        return t
    if re.fullmatch(r"\d{9}", t):
        return f"{t[:5]}-{t[5:]}"
    return None


def phone(text):
    main, *ext = re.split(r"(?:ext|x|poste)\.?\s*(\d+)\s*$", text, flags=re.I)
    d = re.sub(r"\D", "", main)
    d = d[1:] if len(d) == 11 and d[0] == "1" else d
    if len(d) != 10:
        return None
    return f"{d[:3]}-{d[3:6]}-{d[6:]}" + (f" ext. {ext[0]}" if ext and ext[0] else "")


def email(text):
    t = text.strip().strip("<>;,").lower()
    return t if re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[a-z]{2,}", t) else None


def integer(text):
    m = re.fullmatch(r"\s*(\d{1,3})\s*(?:x|/|per|visits?|times?|fois)?.*", text, re.I)
    if m:
        return int(m[1])
    return {"monthly": 12, "quarterly": 4, "twice a year": 2, "semi-annual": 2, "semi annual": 2, "annual": 1, "yearly": 1, "mensuel": 12, "trimestriel": 4}.get(plain(text))


STATUS = {"active": "active", "actif": "active", "open": "active", "current": "active", "a": "active", "expired": "ended", "ended": "ended", "closed": "ended", "expire": "ended",
          "cancelled": "cancelled", "canceled": "cancelled", "annule": "cancelled", "terminated": "cancelled"}


def status(text):
    return STATUS.get(plain(text))


# ---- Money ----

def comma_is_decimal(values):
    """Look at the whole column. '1 234,50' means a comma is the decimal mark; '1,234.50' means it isn't."""
    cleaned = [re.sub(r"[^\d.,]", "", v) for v in values]
    comma = sum(bool(re.search(r",\d{1,2}$", v)) for v in cleaned)
    point = sum(bool(re.search(r"\.\d{1,2}$", v)) for v in cleaned)
    return comma > point


def money(text, decimal_comma=False):
    t = text.strip()
    negative = bool(re.match(r"^\(.*\)$", t)) or "-" in t
    t = re.sub(r"[^\d.,]", "", t)
    if not re.search(r"\d", t):
        return None
    # A value that uses both marks explains itself, whatever the rest of the column does.
    if "," in t and "." in t:
        decimal_comma = t.rfind(",") > t.rfind(".")
    elif re.search(r"\.\d{1,2}$", t):
        decimal_comma = False
    elif re.search(r",\d{1,2}$", t):
        decimal_comma = True
    t = t.replace(".", "").replace(",", ".") if decimal_comma else t.replace(",", "")
    try:
        n = Decimal(t).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    return -n if negative else n


# ---- Dates ----

def date_parts(text):
    """Returns ('sure', date), ('either', day_first, month_first), or None."""
    t = plain(text)
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[t ].*)?", t)
    if m:
        return _sure(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})[-/. ]([a-z]+)\.?[-/., ]+(\d{2,4})", t)
    if m and m[2] in MONTHS:
        return _sure(_year(m[3]), MONTHS[m[2]], int(m[1]))
    m = re.fullmatch(r"([a-z]+)\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{2,4})", t)
    if m and m[1] in MONTHS:
        return _sure(_year(m[3]), MONTHS[m[1]], int(m[2]))
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", t)
    if m:
        a, b, y = int(m[1]), int(m[2]), _year(m[3])
        day_first, month_first = _date(y, b, a), _date(y, a, b)
        if day_first and month_first and day_first != month_first:
            return "either", day_first, month_first
        only = day_first or month_first
        return ("sure", only, "same" if day_first and month_first else "day" if day_first else "month") if only else None
    return None


def _year(y):
    y = int(y)
    return y if y > 99 else 2000 + y if y < 70 else 1900 + y


def _date(y, m, d):
    try:
        return datetime.date(y, m, d) if 1950 <= y <= 2100 else None
    except ValueError:
        return None


def _sure(y, m, d):
    out = _date(y, m, d)
    return ("sure", out, "same") if out else None


def date_order(values):
    """'day', 'month', 'mixed', 'unknown' or 'clear' for a whole column, judged only on dates that can't be read two ways."""
    seen, unclear = set(), 0
    for v in values:
        p = date_parts(v)
        if p and p[0] == "either":
            unclear += 1
        elif p and p[2] != "same":
            seen.add(p[2])
    if not unclear:
        return "clear"
    return "mixed" if len(seen) == 2 else seen.pop() if seen else "unknown"
