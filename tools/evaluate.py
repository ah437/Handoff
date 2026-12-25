"""Run many generated customers through the engine and compare the result with the truth.

    python tools/evaluate.py 200
"""
import datetime
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "addons" / "handoff"), str(ROOT / "addons" / "handoff" / "tests")]
from messy_files import TODAY, make  # noqa: E402

import engine  # noqa: E402
from engine import values  # noqa: E402

RIGHT = {"customer": {"No client": "ref", "Customer Name": "name", "Attention": "contact", "Address": "street", "Town": "city", "Prov/State": "province", "Zip": "postal", "Tel": "phone", "E-mail": "email"},
         "equipment": {"Serial No": "ref", "Unit Description": "name", "Customer No": "customer_ref", "Unit Type": "category", "Model No": "model", "Installed": "installed"},
         "contract": {"Contract #": "ref", "Coverage": "name", "Client": "customer_ref", "Montant annuel": "value", "From": "start", "To": "end", "PM Visits": "visits", "Contract Status": "status"}}


def load(files):
    tables = {}
    for name, raw in files.items():
        t = engine.read(name, raw)
        tables[engine.guess_entity(t)] = t
    return tables


def answer_all(tables, mapping, planted):
    """Answer like a customer who knows the truth. Returns (plan, answers, unexpected questions)."""
    answers, unexpected = {}, []
    for _ in range(6):  # some answers lead to new questions
        plan = engine.analyse(tables, mapping, answers, TODAY)
        if not plan.open_questions:
            return plan, answers, unexpected
        for q in plan.open_questions:
            hit = next((a for _, key, a in planted if q.key == key or q.key.startswith(key + ":")), None)
            if hit is None:
                unexpected.append(q.key)
                hit = "different" if q.kind == "duplicate" else q.options[0][0]
            answers[q.key] = hit
    raise RuntimeError("Questions never ended")


def wrong(plan, truth):
    """Every field that differs from the truth."""
    out = []
    for entity, want in truth.items():
        got = {r.key: r.data for r in plan.records[entity]}
        by_name = {d["name"]: d for d in got.values()}
        for t in want:
            g = got.get(t["ref"]) or (by_name.get(t["name"]) if entity == "equipment" else None)
            if not g:
                out.append((entity, t["ref"], "missing"))
                continue
            for f, v in t.items():
                have = g[f]
                if f == "ref" and str(have).startswith("TEMP-"):
                    continue  # the real serial is gone from the file; the customer was told
                if isinstance(have, datetime.date):
                    have = have.isoformat()
                if f == "value":
                    have, v = float(have), float(v)
                if have != v:
                    out.append((entity, t["ref"], f, v, have))
        extra = len(got) - len(want)
        if extra:
            out.append((entity, "extra records", extra))
    return out


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    total, bad, caught, missed, extra, columns, right, rows, unfated = Counter(), [], 0, Counter(), Counter(), 0, 0, 0, 0
    for seed in range(n):
        files, truth, planted = make(seed)
        tables = load(files)
        mapping = {e: {h: v[0] for h, v in engine.suggest_columns(e, t).items()} for e, t in tables.items()}
        for e in RIGHT:
            columns += len(RIGHT[e])
            right += sum(mapping[e].get(h) == f for h, f in RIGHT[e].items())
        plan, answers, unexpected = answer_all(tables, mapping, planted)
        for kind, key, _ in planted:
            hit = any(a == key or a.startswith(key + ":") for a in answers)
            caught += hit
            missed[kind] += not hit
        extra.update(k.split(":")[0] for k in unexpected)
        rows += sum(len(t.rows) for t in tables.values())
        unfated += sum(len(t.rows) - len(plan.fates[e]) for e, t in tables.items())
        bad += [(seed, *w) for w in wrong(plan, truth)]
        total.update({e: len(v) for e, v in truth.items()})
    print(f"{n} customers, {rows:,} rows in, {sum(total.values()):,} true records")
    print(f"Columns matched: {right} of {columns}")
    print(f"Planted problems asked about: {caught} of {caught + sum(missed.values())}", dict(+missed))
    print(f"Extra questions: {sum(extra.values())}", dict(extra))
    print(f"Rows with no ending: {unfated}")
    print(f"Wrong or missing values after the answers: {len(bad)}", bad[:8])
    sys.exit(bool(bad or unfated or extra or +missed))
