"""Guesses which column goes where, from its name and from what is in it. Every guess has a reason."""
import re
from difflib import SequenceMatcher

from . import values
from .targets import FIELDS


def _name_score(header, words):
    h = re.sub(r"[^a-z0-9/# ]", " ", values.plain(header))
    h = re.sub(r"\s+", " ", h).strip()
    if h in words:
        return 1.0
    return max(SequenceMatcher(None, h, w).ratio() for w in words) * 0.9


CHECKS = {"date": lambda v: bool(values.date_parts(v)), "money": lambda v: bool(re.fullmatch(r"[^\w]*[\d., ]+\W*(cad|usd)?\)?", v.lower())) and values.money(v) is not None,
          "postal": lambda v: bool(values.postal(v)), "phone": lambda v: bool(values.phone(v)), "email": lambda v: "@" in v,
          "province": lambda v: bool(values.province(v)), "integer": lambda v: values.integer(v) is not None, "status": lambda v: bool(values.status(v))}


def _value_score(kind, sample):
    if not sample:
        return None
    if kind in CHECKS:
        return sum(CHECKS[kind](v) for v in sample) / len(sample)
    codes = sum(bool(re.fullmatch(r"[A-Za-z]{0,4}[-# ]?\d[\w.+-]*", v)) for v in sample) / len(sample)
    if kind == "key":
        return len(set(sample)) / len(sample) * (0.4 + 0.6 * codes)
    # Free text shouldn't look like something more specific.
    if codes > 0.8:
        return 0.2 if kind == "text" else 1
    return 1 - max(sum(CHECKS[k](v) for v in sample) / len(sample) for k in ("date", "email", "phone"))


def suggest_columns(entity, table):
    """{header: (field name, confidence 0 to 1, reason)} with each field used once."""
    scored = []
    for header in table.headers:
        sample = [v for v in table.column(header) if v][:60]
        for f in FIELDS[entity]:
            name, value = _name_score(header, f.words.split("|")), _value_score(f.kind, sample)
            total = name if value is None else 0.6 * name + 0.4 * value
            if value is not None and value < 0.3 and f.kind in CHECKS:
                total *= 0.4  # the name fits but the contents clearly don't
            scored.append((round(total, 3), name, value, header, f))
    out, used = {}, set()
    for total, name, value, header, f in sorted(scored, key=lambda s: (-s[0], -s[1])):
        if header in out or f.name in used or total < 0.62 or name < 0.5:
            continue
        reason = "Same name" if name == 1 else f"Name is {name / 0.9:.0%} alike"
        if value is not None and f.kind in CHECKS:
            reason += f", and {value:.0%} of the values look like a {f.label.lower()}"
        out[header], _ = (f.name, total, reason), used.add(f.name)
    return out


def guess_entity(table):
    """Which list is this? The one whose required fields it covers best."""
    def fit(entity):
        got = suggest_columns(entity, table)
        need = [f.name for f in FIELDS[entity] if f.required]
        found = {v[0]: v[1] for v in got.values()}
        return sum(found.get(n, 0) for n in need) / len(need), sum(found.values()) / len(FIELDS[entity])
    return max(FIELDS, key=fit)
