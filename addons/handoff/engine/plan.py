"""The heart of Handoff: files + mapping + answers in, records + questions out.

`analyse` has no side effects and always gives the same result for the same input. That is
what lets a rehearsal stand in for the real thing.

One rule holds throughout: every row in the customer's files ends up somewhere. It is
loaded, merged, left out for a stated reason, or waiting on a question.
"""
import datetime
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field as dc_field
from decimal import Decimal
from difflib import SequenceMatcher

from . import values
from .targets import ENTITIES, FIELDS
from .targets import field as target

SUFFIXES = {"inc", "incorporated", "ltd", "limited", "llc", "corp", "corporation", "co", "company", "ltee", "enr", "the"}
ASK_ABOUT_DUPLICATES_AT = 0.86
ONE = {"customer": "customer", "equipment": "piece of equipment", "contract": "contract"}
MANY = {"customer": "customers", "equipment": "pieces of equipment", "contract": "contracts"}


@dataclass
class Question:
    key: str            # built from the content, so the answer still fits when a newer file arrives
    kind: str
    text: str
    options: list       # [(value, label)]
    rows: int
    examples: list = dc_field(default_factory=list)
    free: str = ""      # "", "money", "date" or "text" when the customer may type an answer
    answer: str = None


@dataclass
class Record:
    entity: str
    key: str
    rows: list
    data: dict


@dataclass
class Plan:
    records: dict
    questions: list
    fixes: dict         # {name: {"count": n, "example": "before -> after"}}
    fates: dict         # {entity: {row number: "load" | "merged: …" | "left out: …" | "waiting: …"}}
    money: dict         # contract values: file, loading, merged, left_out, waiting
    seen: dict = dc_field(default_factory=dict)     # {entity: [Record]}, including the ones still waiting on an answer
    lapsed: set = dc_field(default_factory=set)     # contracts the file calls active although they have ended

    @property
    def open_questions(self):
        return [q for q in self.questions if q.answer is None]

    def fingerprint(self):
        """Changes if anything that would be loaded changes."""
        body = {e: [[r.key, r.data] for r in rs] for e, rs in self.records.items()}
        return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()[:16]


def count(n, entity):
    return f"{n} {ONE[entity] if n == 1 else MANY[entity]}"


def _and(parts):
    parts = [p for p in parts if p]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def simple_name(name):
    words = re.sub(r"[^a-z0-9 ]", " ", values.plain(name).replace("&", " and ")).split()
    return " ".join({"harbour": "harbor", "centre": "center"}.get(w, w) for w in words if w not in SUFFIXES)


class _Builder:
    def __init__(self, tables, mapping, answers, today):
        self.tables, self.answers, self.today = tables, answers, today
        self.columns = {e: {f: h for h, f in mapping.get(e, {}).items() if f} for e in tables}
        self.seen, self.lapsed = {}, set()
        self.questions, self.fates = {}, {e: {} for e in tables}
        self.fixes = defaultdict(lambda: {"count": 0, "example": ""})

    # ---- helpers ----
    def ask(self, key, kind, text, options, rows, examples=(), free=""):
        if key not in self.questions:
            answer = self.answers.get(key)
            if answer is not None and not free and answer not in [o[0] for o in options]:
                answer = None
            self.questions[key] = Question(key, kind, text, options, rows, list(examples)[:4], free, answer)
        return self.questions[key].answer

    def fixed(self, name, before, after):
        f = self.fixes[name]
        f["count"] += 1
        f["example"] = f["example"] or f"{before} \u2192 {after}"

    def fate(self, entity, rows, text):
        for r in rows:
            self.fates[entity][r] = text

    # ---- step 1: one row at a time ----
    def rows_of(self, entity):
        cols, table = self.columns[entity], self.tables[entity]
        styles = {}
        for f in FIELDS[entity]:
            if f.name in cols and f.kind == "date":
                styles[f.name] = self.date_style(entity, f, table.column(cols[f.name]))
            if f.name in cols and f.kind == "money":
                styles[f.name] = values.comma_is_decimal([v for v in table.column(cols[f.name]) if v])
        out = []
        for number, raw in table.rows:
            data, waiting = {}, None
            for f in FIELDS[entity]:
                text = raw.get(cols[f.name], "") if f.name in cols else ""
                data[f.name], problem = self.clean(f, text, styles.get(f.name)) if text else (None, None)
                waiting = waiting or problem
            out.append((number, raw, data, waiting))
        return out

    def date_style(self, entity, f, column):
        order = values.date_order([v for v in column if v])
        if order in ("day", "month"):
            return order
        if order == "clear":
            return "day"
        unclear = [v for v in column if v and (values.date_parts(v) or [""])[0] == "either"]
        first = values.date_parts(unclear[0])
        why = "Some dates here are written day first and others month first." if order == "mixed" else "Nothing in the column settles it."
        return self.ask(f"date:{entity}:{f.name}", "date", f"In the {ENTITIES[entity].lower()} list, does {unclear[0]} under \"{self.columns[entity][f.name]}\" mean {first[1]:%B} {first[1].day} or {first[2]:%B} {first[2].day}? {why}",
                        [("day", f"{first[1]:%B} {first[1].day}, {first[1].year} (day first)"), ("month", f"{first[2]:%B} {first[2].day}, {first[2].year} (month first)")], len(unclear), dict.fromkeys(unclear))

    def clean(self, f, text, style):
        """Returns (value, question key that must be answered first)."""
        if f.kind in ("key", "link"):
            v = re.sub(r"\s+", " ", text).strip()
            return v, None
        if f.kind in ("text", "code"):
            v = re.sub(r"\s+", " ", text).strip()
            return v, None
        if f.kind == "date":
            p = values.date_parts(text)
            if not p:
                self.fixed(f"Unreadable {f.label.lower()} left blank", text, "blank")
                return None, None
            if p[0] == "either":
                if style is None:
                    return None, "a date question"
                v = p[1] if style == "day" else p[2]
            else:
                v = p[1]
            if v.isoformat() != text:
                self.fixed("Dates written the same way", text, v.isoformat())
            return v, None
        if f.kind == "money":
            v = values.money(text, style)
            if v is not None and str(v) != text:
                self.fixed("Amounts turned into numbers", text, f"{v:,.2f}")
            return v, None
        v = getattr(values, f.kind)(text)
        if v is None:
            if f.kind == "status":
                return self.unknown_status(text)
            self.fixed(f"Unreadable {f.label.lower()} left blank", text, "blank")
        elif str(v) != text:
            names = {"province": "Provinces shortened", "postal": "Postal codes tidied", "phone": "Phone numbers tidied", "email": "Emails tidied"}
            if f.kind in names:
                self.fixed(names[f.kind], text, v)
        return v, None

    def unknown_status(self, text):
        rows = sum(values.plain(v) == values.plain(text) for v in self.tables["contract"].column(self.columns["contract"]["status"]))
        a = self.ask(f"status:{values.plain(text)}", "value", f"What does the status \"{text}\" mean?", [("active", "The contract is active"), ("ended", "It has ended"), ("cancelled", "It was cancelled")], rows)
        return (a, None) if a else (None, "a status question")

    # ---- step 2: rows with the same number ----
    def unique(self, entity, rows):
        groups = defaultdict(list)
        label = target(entity, "ref").label.lower()
        damaged = [r for r in rows if r[2]["ref"] and re.fullmatch(r"\d(\.\d+)?E\+?\d+", r[2]["ref"], re.I)]
        if damaged:
            a = self.ask(f"damaged:{entity}", "damaged", f"Excel shortened {len(damaged)} {label}s, like {damaged[0][2]['ref']}. The original digits are gone from this file. What should happen?",
                         [("temporary", "Load them with a temporary number, to fix later"), ("skip", "Leave them out")], len(damaged), [r[2]["name"] or "" for r in damaged])
        for number, raw, data, waiting in rows:
            if (number, raw, data, waiting) in damaged:
                if a is None:
                    self.fate(entity, [number], "waiting: damaged number")
                    continue
                if a == "skip":
                    self.fate(entity, [number], f"left out: {label} was damaged by Excel")
                    continue
                data["ref"] = f"TEMP-{number}"
            if not data["ref"]:
                a2 = self.ask(f"noref:{entity}", "missing", f"Some {MANY[entity]} have no {label}. What should happen?", [("temporary", "Load them with a temporary number, to fix later"), ("skip", "Leave them out")],
                              sum(not r[2]["ref"] for r in rows), [r[2]["name"] or "" for r in rows if not r[2]["ref"]])
                if a2 != "temporary":
                    self.fate(entity, [number], "waiting: no number" if a2 is None else f"left out: no {label}")
                    continue
                data["ref"] = f"TEMP-{number}"
            groups[data["ref"].upper()].append((number, raw, data, waiting))
        out = []
        for ref, group in groups.items():
            distinct = {json.dumps(g[2], sort_keys=True, default=str): g for g in reversed(group)}
            if len(group) > len(distinct):
                for g in group:
                    if g not in distinct.values():
                        self.fate(entity, [g[0]], "merged: exact copy of another row")
                        self.fixed("Exact copies removed", f"row {g[0]}", f"same as row {distinct[json.dumps(g[2], sort_keys=True, default=str)][0]}")
            group = sorted(distinct.values(), key=lambda g: g[0])
            if len(group) > 1:
                differ = [f.label.lower() for f in FIELDS[entity] if len({str(g[2][f.name]) for g in group}) > 1]
                digest = hashlib.sha256("|".join(sorted(json.dumps(g[2], sort_keys=True, default=str) for g in group)).encode()).hexdigest()[:8]
                shown = [_and([f"{target(entity, f.name).label}: {g[2][f.name] or 'blank'}" for f in FIELDS[entity] if f.label.lower() in differ][:3]) for g in group]
                a = self.ask(f"same:{entity}:{ref}:{digest}", "same", f"{target(entity, 'ref').label} {ref} is on {len(group)} rows with a different {_and(differ[:3])}. Which is right?",
                             [(str(i), f"Row {g[0]}. {s}") for i, (g, s) in enumerate(zip(group, shown))] + [("all", f"They're separate {MANY[entity]}. Keep them all.")], len(group))
                if a is None:
                    self.fate(entity, [g[0] for g in group], "waiting: number used twice")
                    continue
                if a == "all":
                    for i, g in enumerate(group[1:], 2):
                        g[2]["ref"] = f"{g[2]['ref']}-{i}"
                else:
                    self.fate(entity, [g[0] for i, g in enumerate(group) if str(i) != a], f"left out: you chose another row for {ref}")
                    group = [group[int(a)]]
            out += group
        return sorted(out, key=lambda g: g[0])

    # ---- step 3: customers who may be the same company ----
    def customers(self, rows):
        ready = [Record("customer", d["ref"], [n], d) for n, _, d, _ in rows if d["name"]]
        for n, _, d, _ in rows:
            if not d["name"]:
                a = self.ask(f"noname:{d['ref']}", "missing", f"Customer {d['ref']} has no name. What is it?", [("skip", "Leave this customer out")], 1, free="text")
                if a and a != "skip":
                    d["name"] = a
                    ready.append(Record("customer", d["ref"], [n], d))
                else:
                    self.fate("customer", [n], "waiting: no name" if a is None else "left out: no name")
        self.alias = {r.key.upper(): r for r in ready}
        blocks = defaultdict(list)
        for r in ready:
            for mark in {r.data["postal"], r.data["phone"], simple_name(r.data["name"])[:5]} - {None, ""}:
                blocks[mark].append(r)
        pairs = {}
        for block in blocks.values():
            if len(block) > 60:
                continue  # a shared switchboard or a very common word says nothing
            for i, x in enumerate(block):
                for y in block[i + 1:]:
                    s = self.alike(x, y)
                    if s >= ASK_ABOUT_DUPLICATES_AT:
                        pairs[tuple(sorted((x.key, y.key)))] = (s, x, y)
        gone = set()
        for (kx, ky), (s, x, y) in sorted(pairs.items(), key=lambda p: -p[1][0]):
            a = self.ask(f"duplicate:{kx}:{ky}", "duplicate", f"Are {x.data['name']} ({x.key}) and {y.data['name']} ({y.key}) the same customer?", [("same", "Yes, merge them"), ("different", "No, keep both")], 2,
                         [", ".join(filter(None, [r.data["name"], r.data["street"], r.data["city"], r.data["phone"]])) for r in (x, y)])
            if a == "same":
                keep, drop = self.alias[x.key.upper()], self.alias[y.key.upper()]
                if keep is drop:
                    continue
                # Keep the number of the fuller record; on a tie, the one that comes first.
                if filled(drop) > filled(keep):
                    keep, drop = drop, keep
                for k, v in drop.data.items():
                    if k != "former":
                        keep.data[k] = keep.data[k] or v
                # Other systems may still use the number that disappears, so it is kept as a former number.
                keep.data["former"] = ", ".join(filter(None, [keep.data.get("former"), drop.key, drop.data.get("former")]))
                keep.rows += drop.rows
                self.fate("customer", drop.rows, f"merged: into {keep.key}")
                for ref, r in self.alias.items():
                    if r is drop:
                        self.alias[ref] = keep
                gone.add(id(drop))
        self.unsure = {k.upper() for key, q in self.questions.items() if q.kind == "duplicate" and q.answer is None for k in key.split(":")[1:]}
        out = [r for r in ready if id(r) not in gone]
        self.seen["customer"] = list(out)
        for r in out:
            self.fate("customer", [r.rows[0]], "waiting: may be a duplicate" if r.key.upper() in self.unsure else "load")
        return out

    @staticmethod
    def alike(x, y):
        name = SequenceMatcher(None, simple_name(x.data["name"]), simple_name(y.data["name"])).ratio()
        same = sum(bool(x.data[f]) and x.data[f] == y.data[f] for f in ("postal", "phone", "email"))
        clash = bool(x.data["postal"] and y.data["postal"] and x.data["postal"] != y.data["postal"])
        # Same name in two places is often two branches, so the name alone isn't enough.
        return min(1.0, 0.78 * name + 0.11 * min(same, 2)) - 0.05 * clash

    # ---- step 4: things that belong to a customer ----
    def owned(self, entity, rows):
        by_name = {simple_name(r.data["name"]): r for r in set_order(self.alias.values())}
        in_file = {raw.get(self.columns["customer"]["ref"], "").upper(): self.fates["customer"].get(n, "") for n, raw in self.tables["customer"].rows}
        out = []
        lost = defaultdict(list)
        for row in rows:
            ref = row[2]["customer_ref"]
            owner = self.alias.get((ref or "").upper()) or by_name.get(simple_name(ref or ""))
            if owner:
                if ref.upper() != owner.key.upper() and ref.upper() not in self.alias:
                    self.fixed("Customers matched by name", ref, owner.key)
                out.append((row, owner))
            elif ref and in_file.get(ref.upper(), "").startswith(("waiting", "left out")):
                # The customer is in the file but isn't settled, so this row shares its ending.
                self.fate(entity, [row[0]], "waiting: its customer" if in_file[ref.upper()].startswith("waiting") else "left out: its customer was left out")
            else:
                lost[ref or ""].append(row)
        self.lost[entity] = lost
        return out

    def ask_owner(self, ref):
        counts = {e: len(self.lost.get(e, {}).get(ref, [])) for e in ("equipment", "contract")}
        things = _and([count(n, e) for e, n in counts.items() if n])
        left = set_order(self.alias.values())
        def near(r):
            return max(SequenceMatcher(None, ref.upper(), r.key.upper()).ratio() * 0.95, SequenceMatcher(None, simple_name(ref), simple_name(r.data["name"])).ratio())
        options = [(r.key, f"{r.data['name']} ({r.key})") for r in sorted(left, key=lambda r: -near(r))[:3] if near(r) > 0.55] if ref else []
        text = f"{things[0].upper() + things[1:]} belong{'s' if sum(counts.values()) == 1 else ''} to customer \"{ref}\", who isn't in the customer list. Who should {'it' if sum(counts.values()) == 1 else 'they'} go to?" if ref else \
               f"{things[0].upper() + things[1:]} {'has' if sum(counts.values()) == 1 else 'have'} no customer. Which customer number should be used?"
        return self.ask(f"owner:{ref}", "owner", text, options + [("skip", "Leave out")], sum(counts.values()), [r[2]["name"] or r[2]["ref"] for e in self.lost.values() for r in e.get(ref, [])], free="customer")

    def settle_owners(self, entity, owned):
        for ref, rows in self.lost[entity].items():
            a = self.ask_owner(ref)
            owner = self.alias.get((a or "").upper())
            for row in rows:
                if owner:
                    owned.append((row, owner))
                elif a == "skip":
                    self.fate(entity, [row[0]], "left out: customer isn't in the list")
                else:
                    self.fate(entity, [row[0]], "waiting: customer not found")
        return sorted(owned, key=lambda o: o[0][0])

    def equipment(self, owned):
        out = []
        for (n, _, d, waiting), owner in owned:
            d["name"] = d["name"] or d["model"] or d["category"] or "Unnamed equipment"
            d["customer_ref"] = owner.key
            r = Record("equipment", d["ref"], [n], d)
            hold = waiting or ("a customer that may be a duplicate" if owner.key.upper() in self.unsure else None)
            self.fate("equipment", [n], f"waiting: {hold}" if hold else "load")
            out.append(r)
        self.seen["equipment"] = list(out)
        return out

    def contracts(self, owned):
        out, ended = [], []
        for (n, _, d, waiting), owner in owned:
            d["customer_ref"] = owner.key
            if waiting:
                self.fate("contract", [n], f"waiting: {waiting}")
                continue
            if d["value"] is None:
                a = self.ask(f"value:{d['ref']}", "missing", f"Contract {d['ref']} for {owner.data['name']} has no yearly value. What is it?", [("0", "It's free"), ("skip", "Leave this contract out")], 1, free="money")
                d["value"] = values.money(a) if a and a != "skip" else None
                if d["value"] is None:
                    self.fate("contract", [n], "waiting: no value" if a is None else "left out: no value")
                    continue
            if d["start"] is None:
                a = self.ask(f"start:{d['ref']}", "missing", f"Contract {d['ref']} for {owner.data['name']} has no start date. When did it start?", [("skip", "Leave this contract out")], 1, free="date")
                p = values.date_parts(a) if a and a != "skip" else None
                d["start"] = p[1] if p and p[0] == "sure" else None
                if d["start"] is None:
                    self.fate("contract", [n], "left out: no start date" if a == "skip" else "waiting: no start date")
                    continue
            if d["end"] and d["end"] < d["start"]:
                a = self.ask(f"span:{d['ref']}:{d['start']}:{d['end']}", "span", f"Contract {d['ref']} for {owner.data['name']} ends ({d['end']}) before it starts ({d['start']}). What's right?",
                             [("swap", "The two dates are switched"), ("open", "Ignore the end date"), ("skip", "Leave this contract out")], 1)
                if a == "swap":
                    d["start"], d["end"] = d["end"], d["start"]
                elif a == "open":
                    d["end"] = None
                else:
                    self.fate("contract", [n], "waiting: dates are switched" if a is None else "left out: dates didn't make sense")
                    continue
            d["status"] = d["status"] or "active"
            if d["status"] == "active" and d["end"] and d["end"] < self.today:
                d["status"] = "ended"
                self.lapsed.add(d["ref"])
            r = Record("contract", d["ref"], [n], d)
            out.append(r)
            if d["status"] != "active":
                ended.append(r)
            self.fate("contract", [n], "waiting: a customer that may be a duplicate" if owner.key.upper() in self.unsure else "load")
        self.seen["contract"] = list(out)
        if ended:
            a = self.ask("scope:ended", "scope", f"{count(len(ended), 'contract')} {'has' if len(ended) == 1 else 'have'} already ended or been cancelled. Bring them into the new system?",
                         [("all", "Yes, keep the history"), ("active", "No, only active contracts")], len(ended), [f"{r.key}, {r.data['status']}" for r in ended])
            if a != "all":
                for r in ended:
                    self.fate("contract", r.rows, "waiting: whether to bring old contracts" if a is None else "left out: already ended")
                out = [r for r in out if r not in ended] if a else out
        return out

    # ---- all together ----
    def build(self):
        rows = {e: self.unique(e, self.rows_of(e)) for e in self.tables}
        records = {"customer": self.customers(rows.get("customer", []))}
        self.lost = {}
        owned = {e: self.owned(e, rows[e]) for e in ("equipment", "contract") if e in rows}
        if "equipment" in owned:
            records["equipment"] = self.equipment(self.settle_owners("equipment", owned["equipment"]))
        if "contract" in owned:
            records["contract"] = self.contracts(self.settle_owners("contract", owned["contract"]))
        for entity in records:
            records[entity] = [r for r in records[entity] if self.fates[entity].get(r.rows[0]) == "load"]
        return Plan(records, sorted(self.questions.values(), key=lambda q: (-q.rows, q.key)), dict(self.fixes), self.fates, self.totals(), self.seen, self.lapsed)

    def totals(self):
        """Every dollar in the contract file, by where its row ended up. Read from the raw file, not from the clean records."""
        out = Counter({k: Decimal(0) for k in ("file", "load", "merged", "left out", "waiting")})
        header = self.columns.get("contract", {}).get("value")
        if header:
            style = values.comma_is_decimal([v for v in self.tables["contract"].column(header) if v])
            for number, raw in self.tables["contract"].rows:
                v = values.money(raw[header], style) or Decimal(0)
                out["file"] += v
                out[self.fates["contract"].get(number, "waiting").split(":")[0]] += v
        return dict(out)


def filled(record):
    return sum(bool(v) for k, v in record.data.items() if k != "former")


def set_order(items):
    return list({id(i): i for i in items}.values())


def analyse(tables, mapping, answers=None, today=None):
    """tables: {entity: Table}. mapping: {entity: {header: field name}}. answers: {question key: value}."""
    for entity in tables:
        got = set(mapping.get(entity, {}).values())
        missing = [f.label for f in FIELDS[entity] if f.required and f.name not in got]
        if missing:
            raise ValueError(f"{ENTITIES[entity]}: choose a column for {_and(missing).lower()}.")
    if "customer" not in tables:
        raise ValueError("Add the customer list first. Everything else belongs to a customer.")
    return _Builder(tables, mapping, answers or {}, today or datetime.date.today()).build()
