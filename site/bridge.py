"""Connects the page to the engine. The page only ever sees JSON."""
import datetime
import json
from collections import Counter

import engine

files, mapping, answers = {}, {}, {}


def add(name, raw):
    table = engine.read(name, bytes(raw))
    entity = engine.guess_entity(table)
    files[entity] = (name, table)
    mapping[entity] = {h: got[0] for h, got in engine.suggest_columns(entity, table).items()}


def reset():
    files.clear(), mapping.clear(), answers.clear()


def look(today=None):
    today = datetime.date.fromisoformat(today) if today else datetime.date.today()
    out = {"files": [{"list": e, "label": engine.ENTITIES[e], "name": n, "rows": len(t.rows), "notes": t.notes,
                      "fields": [[f.name, f.label, f.required] for f in engine.FIELDS[e]],
                      "columns": [{"name": h, "field": mapping[e].get(h) or "", "sample": next((v for v in t.column(h) if v), "")} for h in t.headers]} for e, (n, t) in files.items()]}
    try:
        plan = engine.analyse({e: t for e, (_n, t) in files.items()}, mapping, answers, today)
    except ValueError as problem:
        return json.dumps({**out, "problem": str(problem)})
    table = []
    for e, fates in plan.fates.items():
        c = Counter(f.split(":")[0] for f in fates.values())
        table.append([engine.ENTITIES[e], len(fates), c["load"], c["merged"], c["left out"], c["waiting"]])
    return json.dumps({**out, "found": engine.findings(plan, today), "table": table, "fixes": plan.fixes,
                       "questions": [{"key": q.key, "text": q.text, "options": q.options, "rows": q.rows, "examples": q.examples, "free": q.free, "answer": q.answer} for q in plan.questions]})


def choose(entity, header, field):
    for h, f in mapping[entity].items():
        if field and f == field:
            mapping[entity][h] = None
    mapping[entity][header] = field or None


def answer(key, value):
    answers[key] = value


def case(text):
    try:
        inputs = {k: tuple(v) for k, v in json.loads(text).items()}
        return json.dumps({**engine.business_case(inputs), "first": [engine.INPUTS[k][0] for k, _n in engine.swing(inputs)[:2]]})
    except ValueError as problem:
        return json.dumps({"problem": str(problem)})


def inputs():
    return json.dumps(engine.INPUTS)
